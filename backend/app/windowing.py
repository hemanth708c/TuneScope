"""Deterministic full-window slicing and transparent track-level voting."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class AudioWindow:
    index: int
    start_sample: int
    end_sample: int
    sample_count: int
    end_aligned: bool
    overlap_with_previous_samples: int


def build_windows(
    total_samples: int,
    *,
    window_samples: int,
    hop_samples: int,
    minimum_samples: int,
    max_windows: int,
) -> list[AudioWindow]:
    """Return full windows only; permit one natural short clip if training-like.

    A final window is aligned to the end of the recording when regular hop
    positions do not already end there. No waveform padding is ever performed.
    """
    if total_samples < minimum_samples:
        raise ValueError(
            f"Audio is too short: {total_samples} samples; minimum is {minimum_samples}."
        )
    if total_samples < window_samples:
        return [AudioWindow(0, 0, total_samples, total_samples, True, 0)]

    starts = list(range(0, total_samples - window_samples + 1, hop_samples))
    last_start = total_samples - window_samples
    if starts[-1] != last_start:
        starts.append(last_start)
    if len(starts) > max_windows:
        raise OverflowError(f"Audio requires {len(starts)} windows; limit is {max_windows}.")

    result = []
    previous_end = 0
    for index, start in enumerate(starts):
        end = start + window_samples
        overlap = max(0, previous_end - start) if index else 0
        result.append(
            AudioWindow(
                index=index,
                start_sample=start,
                end_sample=end,
                sample_count=end - start,
                end_aligned=(end == total_samples),
                overlap_with_previous_samples=overlap,
            )
        )
        previous_end = end
    return result


def summarize_votes(
    window_predictions: list[dict[str, str]],
    model_names: list[str],
    genres: list[str],
) -> dict[str, object]:
    """Summarize model-window votes; withhold genre unless strictly >50%."""
    vote_counts = Counter(
        genre for predictions in window_predictions for genre in predictions.values()
    )
    total_votes = sum(vote_counts.values())
    # Include zero-count supported genres in a stable, explicit response.
    all_counts = {genre: int(vote_counts.get(genre, 0)) for genre in genres}
    ranked = sorted(all_counts.items(), key=lambda item: item[1], reverse=True)
    top_count = ranked[0][1] if ranked else 0
    leaders = [genre for genre, count in ranked if count == top_count and top_count > 0]
    consensus = leaders[0] if len(leaders) == 1 and top_count * 2 > total_votes else None

    stability: dict[str, dict[str, object]] = {}
    for model in model_names:
        counts = Counter(row[model] for row in window_predictions if model in row)
        ordered = {genre: int(counts.get(genre, 0)) for genre in genres}
        highest = max(ordered.values(), default=0)
        modes = [genre for genre, count in ordered.items() if count == highest and highest > 0]
        windows = sum(counts.values())
        stability[model] = {
            "windows_analyzed": windows,
            "genre_vote_counts": ordered,
            "most_frequent_genre": modes[0] if len(modes) == 1 else None,
            "agreement_percent": (100.0 * highest / windows) if windows else None,
            "mode_tied": len(modes) > 1,
        }

    return {
        "vote_counts": all_counts,
        "total_votes": total_votes,
        "consensus": consensus is not None,
        "final_genre": consensus,
        "agreement_score": (100.0 * top_count / total_votes) if consensus else None,
        "leading_vote_share": (100.0 * top_count / total_votes) if total_votes else None,
        "model_stability": stability,
    }
