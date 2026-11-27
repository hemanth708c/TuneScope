"""Extract the 58 scalar features used by the local GTZAN classifiers.

The feature names/order and broad Librosa recipe mirror the public
features_30_sec.csv convention. Some historical details (Librosa version and
the exact original extractor revision) are not recorded in the local project;
see the module constants and comments where behavior is version-sensitive.
"""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import Mapping

import numpy as np


TARGET_SAMPLE_RATE = 22_050
SUPPORTED_SUFFIXES = {".wav", ".mp3"}

# Numeric column order in ML models/Data/features_30_sec.csv. `length` is the
# loaded mono waveform's sample count; it is not a Librosa descriptor.
FEATURE_NAMES = (
    "length",
    "chroma_stft_mean", "chroma_stft_var",
    "rms_mean", "rms_var",
    "spectral_centroid_mean", "spectral_centroid_var",
    "spectral_bandwidth_mean", "spectral_bandwidth_var",
    "rolloff_mean", "rolloff_var",
    "zero_crossing_rate_mean", "zero_crossing_rate_var",
    "harmony_mean", "harmony_var",
    "perceptr_mean", "perceptr_var",
    "tempo",
    *(name for i in range(1, 21) for name in (f"mfcc{i}_mean", f"mfcc{i}_var")),
)


def _mean_var(values: np.ndarray) -> tuple[float, float]:
    """Return whole-array mean and population variance (NumPy ddof=0)."""
    return float(np.mean(values)), float(np.var(values))


def extract_features(audio_path: str | Path) -> dict[str, float]:
    """Return the ordered 58-feature mapping for a WAV or MP3 file.

    Audio is decoded to mono at 22,050 Hz, matching librosa.load's historical
    default used by the GTZAN feature recipe. The complete decoded clip is
    summarized (no crop or padding). MP3 decoding depends on an available
    Librosa audio backend such as FFmpeg/audioread.
    """
    path = Path(audio_path)
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported audio extension {path.suffix!r}; use WAV or MP3.")

    import librosa

    y, sr = librosa.load(path, sr=TARGET_SAMPLE_RATE, mono=True)
    return extract_features_from_array(y, sr)


def extract_features_from_array(y: np.ndarray, sr: int) -> dict[str, float]:
    """Extract the same ordered 58 features from one mono waveform window.

    The backend decodes an upload once at ``TARGET_SAMPLE_RATE`` and passes
    slices of that waveform here. This function performs no resampling,
    padding, or length adjustment; ``length`` is the actual sample count.
    """
    import librosa

    y = np.asarray(y, dtype=np.float32)
    if y.size == 0:
        raise ValueError("Audio file contains no decoded samples.")
    if y.ndim != 1:
        raise ValueError("Audio window must be a one-dimensional mono waveform.")
    if sr != TARGET_SAMPLE_RATE:
        raise ValueError(
            f"Audio window sample rate must be {TARGET_SAMPLE_RATE} Hz, got {sr} Hz."
        )

    # Librosa 0.8.1 used reflection padding by default for these STFT-based
    # features. Newer Librosa versions changed several defaults to constant
    # padding, so specify the older behavior for compatibility with this CSV.
    chroma = librosa.feature.chroma_stft(y=y, sr=sr, pad_mode="reflect")
    rms = librosa.feature.rms(y=y, pad_mode="reflect")
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr, pad_mode="reflect")
    bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr, pad_mode="reflect")
    rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr, pad_mode="reflect")
    zcr = librosa.feature.zero_crossing_rate(y=y)
    # Librosa 0.8.1's effects.hpss did not expose pad_mode; its internal STFT
    # used reflection padding by default. Newer versions expose the parameter.
    if "pad_mode" in inspect.signature(librosa.effects.hpss).parameters:
        harmonic, percussive = librosa.effects.hpss(y=y, pad_mode="reflect")
    else:
        harmonic, percussive = librosa.effects.hpss(y=y)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20, pad_mode="reflect")

    # The CSV tempo values match the tempo output from beat_track on the tested
    # GTZAN clips. A standalone tempo estimate can select a different octave.
    tempo_values, _ = librosa.beat.beat_track(y=y, sr=sr)
    tempo_values = np.asarray(tempo_values).reshape(-1)
    tempo = float(tempo_values[0])

    result: dict[str, float] = {"length": float(y.size)}
    for prefix, values in (
        ("chroma_stft", chroma),
        ("rms", rms),
        ("spectral_centroid", centroid),
        ("spectral_bandwidth", bandwidth),
        ("rolloff", rolloff),
        ("zero_crossing_rate", zcr),
        ("harmony", harmonic),
        ("perceptr", percussive),
    ):
        mean, var = _mean_var(values)
        result[f"{prefix}_mean"] = mean
        result[f"{prefix}_var"] = var
    result["tempo"] = tempo
    for index, coefficients in enumerate(mfcc, start=1):
        mean, var = _mean_var(coefficients)
        result[f"mfcc{index}_mean"] = mean
        result[f"mfcc{index}_var"] = var

    # Enforce the model's exact contract, independently of construction order.
    return {name: result[name] for name in FEATURE_NAMES}


def as_vector(features: Mapping[str, float]) -> np.ndarray:
    """Convert an extracted mapping to the trained model's exact column order."""
    missing = [name for name in FEATURE_NAMES if name not in features]
    if missing:
        raise ValueError(f"Missing required features: {', '.join(missing)}")
    return np.asarray([features[name] for name in FEATURE_NAMES], dtype=np.float64)
