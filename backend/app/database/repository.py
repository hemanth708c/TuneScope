"""Atomic persistence for completed prediction response snapshots."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.orm import Session

from backend.app.database.models import (
    AnalysisHistory,
    AnalysisModelOutput,
    AnalysisWindow,
    AnalysisWindowPrediction,
    MODEL_KEYS,
)
from backend.app.schemas import (
    HistoryListItem,
    HistoryListResponse,
    HistoryDetailResponse,
    ModelPredictionResponse,
    PredictResponse,
    UploadedFileInfo,
)
from backend.app.windowing import summarize_votes

SessionFactory = Callable[[], Session]


def persist_analysis(response: PredictResponse, session_factory: SessionFactory) -> uuid.UUID:
    """Save one fully computed analysis in one transaction and return its ID."""
    expected_models = set(MODEL_KEYS)
    if set(response.predictions) != expected_models:
        raise ValueError("Analysis must contain first-window outputs for all four saved models.")
    if len(response.windows) != response.windows_analyzed:
        raise ValueError("Analysis window count does not match its window metadata.")
    for item in response.windows:
        if set(item["predictions"]) != expected_models:
            raise ValueError("Every analysis window must contain predictions from all four models.")

    analysis_id = uuid.uuid4()
    uploaded = response.uploaded_file
    analysis = AnalysisHistory(
        id=analysis_id,
        filename=response.filename,
        uploaded_file_size_bytes=uploaded.size_bytes,
        content_type=uploaded.content_type,
        features_extracted=response.features_extracted,
        predictions_scope=response.predictions_scope,
        window_duration_seconds=response.window_duration_seconds,
        hop_duration_seconds=response.hop_duration_seconds,
        windows_analyzed=response.windows_analyzed,
        total_votes=response.total_votes,
        consensus=response.consensus,
        final_genre=response.final_genre,
        agreement_score=response.agreement_score,
        leading_vote_share=response.leading_vote_share,
        agreement_label=response.agreement_label,
        agreement_disclaimer=response.agreement_disclaimer,
        probability_disclaimer=response.probability_disclaimer,
    )

    session = session_factory()
    try:
        session.add(analysis)
        session.flush()
        for item in response.windows:
            window = AnalysisWindow(
                analysis_id=analysis_id,
                window_index=int(item["window_index"]),
                start_sample=int(item["start_sample"]),
                end_sample=int(item["end_sample"]),
                sample_count=int(item["sample_count"]),
                start_seconds=float(item["start_seconds"]),
                end_seconds=float(item["end_seconds"]),
                end_aligned=bool(item["end_aligned"]),
                overlap_with_previous_samples=int(item["overlap_with_previous_samples"]),
                overlap_with_previous_seconds=float(item["overlap_with_previous_seconds"]),
                overlaps_previous=bool(item["overlaps_previous"]),
            )
            session.add(window)
            session.flush()
            predictions = item["predictions"]
            for model_key, genre in predictions.items():
                session.add(
                    AnalysisWindowPrediction(
                        window_id=window.id,
                        model_key=model_key,
                        predicted_genre=genre,
                    )
                )

        for model_key, prediction in response.predictions.items():
            session.add(
                AnalysisModelOutput(
                    analysis_id=analysis_id,
                    model_key=model_key,
                    probabilities_supported=prediction.probabilities_supported,
                    class_probabilities=prediction.class_probabilities,
                    probability_note=prediction.probability_note,
                )
            )
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    return analysis_id


def list_analyses(
    session_factory: SessionFactory,
    *,
    limit: int,
    offset: int,
) -> HistoryListResponse:
    """Return a newest-first page of analysis summaries and the total count."""
    with session_factory() as session:
        total = session.scalar(select(func.count()).select_from(AnalysisHistory)) or 0
        rows = session.scalars(
            select(AnalysisHistory)
            .order_by(AnalysisHistory.created_at.desc(), AnalysisHistory.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        items = [
            HistoryListItem(
                analysis_id=row.id,
                filename=row.filename,
                created_at=row.created_at,
                consensus=row.consensus,
                final_genre=row.final_genre,
                agreement_score=row.agreement_score,
                leading_vote_share=row.leading_vote_share,
                windows_analyzed=row.windows_analyzed,
                total_votes=row.total_votes,
            )
            for row in rows
        ]
    return HistoryListResponse(items=items, total=total, limit=limit, offset=offset)


def get_analysis_detail(
    session_factory: SessionFactory,
    analysis_id: uuid.UUID,
    *,
    genres: list[str],
) -> HistoryDetailResponse | None:
    """Rebuild the complete prediction response from persisted normalized rows."""
    with session_factory() as session:
        analysis = session.scalar(
            select(AnalysisHistory)
            .where(AnalysisHistory.id == analysis_id)
            .options(
                selectinload(AnalysisHistory.windows).selectinload(AnalysisWindow.predictions),
                selectinload(AnalysisHistory.model_outputs),
            )
        )
        if analysis is None:
            return None

        windows = sorted(analysis.windows, key=lambda item: item.window_index)
        labels_by_window: list[dict[str, str]] = []
        window_details: list[dict[str, object]] = []
        for window in windows:
            labels = {item.model_key: item.predicted_genre for item in window.predictions}
            if set(labels) != set(MODEL_KEYS):
                raise ValueError("Stored window is missing one or more model predictions.")
            labels_by_window.append(labels)
            window_details.append(
                {
                    "window_index": window.window_index,
                    "start_sample": window.start_sample,
                    "end_sample": window.end_sample,
                    "sample_count": window.sample_count,
                    "start_seconds": window.start_seconds,
                    "end_seconds": window.end_seconds,
                    "end_aligned": window.end_aligned,
                    "overlap_with_previous_samples": window.overlap_with_previous_samples,
                    "overlap_with_previous_seconds": window.overlap_with_previous_seconds,
                    "overlaps_previous": window.overlaps_previous,
                    "predictions": labels,
                }
            )

        if len(windows) != analysis.windows_analyzed or not labels_by_window:
            raise ValueError("Stored analysis window count does not match its saved windows.")

        first_labels = labels_by_window[0]
        outputs = {item.model_key: item for item in analysis.model_outputs}
        if set(outputs) != set(MODEL_KEYS):
            raise ValueError("Stored analysis is missing first-window model outputs.")
        first_predictions = {
            model_key: ModelPredictionResponse(
                predicted_genre=first_labels[model_key],
                probabilities_supported=outputs[model_key].probabilities_supported,
                class_probabilities=outputs[model_key].class_probabilities,
                probability_note=outputs[model_key].probability_note,
            )
            for model_key in MODEL_KEYS
        }
        derived = summarize_votes(labels_by_window, list(MODEL_KEYS), genres)

        return HistoryDetailResponse(
            analysis_id=analysis.id,
            created_at=analysis.created_at,
            filename=analysis.filename,
            uploaded_file=UploadedFileInfo(
                filename=analysis.filename,
                size_bytes=analysis.uploaded_file_size_bytes,
                content_type=analysis.content_type,
            ),
            features_extracted=analysis.features_extracted,
            predictions_scope=analysis.predictions_scope,
            predictions=first_predictions,
            window_duration_seconds=analysis.window_duration_seconds,
            hop_duration_seconds=analysis.hop_duration_seconds,
            windows_analyzed=analysis.windows_analyzed,
            windows=window_details,
            consensus=analysis.consensus,
            vote_counts=derived["vote_counts"],
            total_votes=analysis.total_votes,
            final_genre=analysis.final_genre,
            agreement_score=analysis.agreement_score,
            leading_vote_share=analysis.leading_vote_share,
            model_stability=derived["model_stability"],
            agreement_label=analysis.agreement_label,
            agreement_disclaimer=analysis.agreement_disclaimer,
            probability_disclaimer=analysis.probability_disclaimer,
        )


def delete_analysis(session_factory: SessionFactory, analysis_id: uuid.UUID) -> bool:
    """Delete an analysis; database FKs cascade to all child prediction rows."""
    with session_factory() as session:
        analysis = session.get(AnalysisHistory, analysis_id)
        if analysis is None:
            return False
        session.delete(analysis)
        session.commit()
        return True
