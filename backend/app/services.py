"""Upload validation and multi-window prediction orchestration."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import librosa
import soundfile as sf
from fastapi import HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.app.schemas import ModelPredictionResponse, PredictResponse, UploadedFileInfo
from backend.app.windowing import AudioWindow, build_windows, summarize_votes
from ml.feature_extractor import (
    SUPPORTED_SUFFIXES,
    TARGET_SAMPLE_RATE,
    extract_features_from_array,
)
from ml.prediction_service import GenrePredictionService

logger = logging.getLogger(__name__)

TRAINING_MEDIAN_SAMPLES = 661_794
TRAINING_MIN_SAMPLES = 660_000
WINDOW_SAMPLES = TRAINING_MEDIAN_SAMPLES
HOP_SAMPLES = 330_750  # 15 seconds at 22,050 Hz.
MAX_ANALYSIS_WINDOWS = 128
READ_CHUNK_BYTES = 64 * 1024


class WindowFeatureError(Exception):
    pass


class WindowPredictionError(Exception):
    pass


def _valid_audio_signature(suffix: str, header: bytes) -> bool:
    if suffix == ".wav":
        return len(header) >= 12 and header[:4] in (b"RIFF", b"RF64") and header[8:12] == b"WAVE"
    if suffix == ".mp3":
        has_id3 = header.startswith(b"ID3")
        has_mpeg_frame = len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
        return has_id3 or has_mpeg_frame
    return False


async def read_validated_upload(upload: UploadFile, *, suffix: str, max_upload_bytes: int) -> bytes:
    """Read a bounded upload into memory, validating non-empty bytes/signature."""
    chunks: list[bytes] = []
    size = 0
    header = bytearray()
    while chunk := await upload.read(READ_CHUNK_BYTES):
        size += len(chunk)
        if size > max_upload_bytes:
            limit_mib = max_upload_bytes / (1024 * 1024)
            raise HTTPException(status_code=413, detail=f"Audio upload exceeds the {limit_mib:g} MiB limit.")
        if len(header) < 12:
            header.extend(chunk[: 12 - len(header)])
        chunks.append(chunk)
    if size == 0:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if not _valid_audio_signature(suffix, bytes(header)):
        raise HTTPException(status_code=400, detail="File contents do not match the WAV or MP3 file extension.")
    return b"".join(chunks)


def _decode_audio(data: bytes) -> tuple[object, int]:
    """Decode once to mono, 22,050 Hz using the established Librosa recipe."""
    waveform, sample_rate = librosa.load(io.BytesIO(data), sr=TARGET_SAMPLE_RATE, mono=True)
    if waveform.size == 0:
        raise ValueError("Audio file contains no decoded samples.")
    return waveform, sample_rate


def _prediction_response(prediction: object) -> ModelPredictionResponse:
    has_probabilities = prediction.class_probabilities is not None
    note = (
        "Model-provided probabilities; not calibrated confidence."
        if has_probabilities
        else "The saved SVM does not provide predict_proba; no probability score is available."
    )
    return ModelPredictionResponse(
        predicted_genre=prediction.predicted_genre,
        probabilities_supported=has_probabilities,
        class_probabilities=prediction.class_probabilities,
        probability_note=note,
    )


def _analyze_windows(
    waveform: object,
    sample_rate: int,
    prediction_service: GenrePredictionService,
) -> tuple[list[AudioWindow], list[dict[str, object]], list[dict[str, str]], list[dict[str, object]]]:
    windows = build_windows(
        int(waveform.size),
        window_samples=WINDOW_SAMPLES,
        hop_samples=HOP_SAMPLES,
        minimum_samples=TRAINING_MIN_SAMPLES,
        max_windows=MAX_ANALYSIS_WINDOWS,
    )
    details: list[dict[str, object]] = []
    label_rows: list[dict[str, str]] = []
    full_results: list[dict[str, object]] = []
    for window in windows:
        audio_slice = waveform[window.start_sample:window.end_sample]
        try:
            features = extract_features_from_array(audio_slice, sample_rate)
        except Exception as exc:
            raise WindowFeatureError(f"Feature extraction failed for window {window.index}.") from exc
        try:
            results = prediction_service.predict_all(features)
        except Exception as exc:
            raise WindowPredictionError(f"Model prediction failed for window {window.index}.") from exc
        labels = {model: prediction.predicted_genre for model, prediction in results.items()}
        label_rows.append(labels)
        full_results.append(results)
        details.append(
            {
                "window_index": window.index + 1,
                "start_sample": window.start_sample,
                "end_sample": window.end_sample,
                "sample_count": window.sample_count,
                "start_seconds": window.start_sample / sample_rate,
                "end_seconds": window.end_sample / sample_rate,
                "end_aligned": window.end_aligned,
                "overlap_with_previous_samples": window.overlap_with_previous_samples,
                "overlap_with_previous_seconds": window.overlap_with_previous_samples / sample_rate,
                "overlaps_previous": window.overlap_with_previous_samples > 0,
                "predictions": labels,
            }
        )
    return windows, details, label_rows, full_results


async def predict_upload(
    upload: UploadFile,
    prediction_service: GenrePredictionService,
    *,
    max_upload_bytes: int,
) -> PredictResponse:
    filename = Path(upload.filename or "").name
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        await upload.close()
        raise HTTPException(status_code=415, detail="Unsupported audio type. Upload a WAV or MP3 file.")

    try:
        data = await read_validated_upload(upload, suffix=suffix, max_upload_bytes=max_upload_bytes)
        try:
            # Metadata preflight prevents decoding arbitrarily long audio before the window cap is checked.
            info = await run_in_threadpool(sf.info, io.BytesIO(data))
            expected_samples = round(info.frames * TARGET_SAMPLE_RATE / info.samplerate)
            rough_window_count = 1 if expected_samples < WINDOW_SAMPLES else (
                max(1, (expected_samples - WINDOW_SAMPLES) // HOP_SAMPLES + 1)
                + (1 if (expected_samples - WINDOW_SAMPLES) % HOP_SAMPLES else 0)
            )
            if expected_samples < TRAINING_MIN_SAMPLES:
                raise HTTPException(
                    status_code=422,
                    detail=f"Audio is too short for reliable feature extraction; minimum supported duration is {TRAINING_MIN_SAMPLES / TARGET_SAMPLE_RATE:.3f} seconds.",
                )
            if rough_window_count > MAX_ANALYSIS_WINDOWS:
                raise HTTPException(
                    status_code=413,
                    detail=f"Audio requires too many analysis windows (limit {MAX_ANALYSIS_WINDOWS}).",
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.info("Audio metadata inspection failed for %r", filename, exc_info=True)
            raise HTTPException(status_code=422, detail="Could not decode the uploaded audio file.") from exc

        try:
            waveform, sample_rate = await run_in_threadpool(_decode_audio, data)
            windows, details, labels, results = await run_in_threadpool(
                _analyze_windows, waveform, sample_rate, prediction_service
            )
        except ValueError as exc:
            if "too short" in str(exc):
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            logger.info("Feature extraction rejected upload %r: %s", filename, exc)
            raise HTTPException(status_code=422, detail="Could not decode audio or extract the required features.") from exc
        except OverflowError as exc:
            raise HTTPException(status_code=413, detail=f"Audio requires too many analysis windows (limit {MAX_ANALYSIS_WINDOWS}).") from exc
        except WindowPredictionError as exc:
            logger.exception("Model prediction failed for upload %r", filename, exc_info=exc)
            raise HTTPException(status_code=500, detail="Audio features were extracted, but model prediction failed.") from exc
        except WindowFeatureError as exc:
            logger.info("Feature extraction failed for upload %r", filename, exc_info=exc)
            raise HTTPException(status_code=422, detail="Could not decode audio or extract the required features.") from exc
        except HTTPException:
            raise
        except Exception as exc:
            logger.info("Audio extraction failed for upload %r", filename, exc_info=True)
            raise HTTPException(status_code=422, detail="Could not decode audio or extract the required features.") from exc

        model_names = list(prediction_service.models)
        genres = [str(value) for value in next(iter(prediction_service.models.values())).classes_]
        summary = summarize_votes(labels, model_names, genres)
        first_predictions = {
            model_name: _prediction_response(prediction)
            for model_name, prediction in results[0].items()
        }
        return PredictResponse(
            filename=filename,
            uploaded_file=UploadedFileInfo(
                filename=filename,
                size_bytes=len(data),
                content_type=upload.content_type,
            ),
            features_extracted=58,
            predictions_scope="first_window",
            predictions=first_predictions,
            window_duration_seconds=WINDOW_SAMPLES / TARGET_SAMPLE_RATE,
            hop_duration_seconds=HOP_SAMPLES / TARGET_SAMPLE_RATE,
            windows_analyzed=len(windows),
            windows=details,
            **summary,
        )
    finally:
        await upload.close()
