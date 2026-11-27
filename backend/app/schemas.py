"""Response models exposed in the generated OpenAPI documentation."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(description="healthy when all four saved models and the database are ready")
    backend_ready: bool
    all_models_loaded: bool
    database_ready: bool
    loaded_models: list[str]
    expected_models: list[str]


class ModelInfo(BaseModel):
    name: str
    probabilities_supported: bool
    probability_note: str


class ModelsResponse(BaseModel):
    models: list[ModelInfo]


class GenresResponse(BaseModel):
    genres: list[str]


class ModelPredictionResponse(BaseModel):
    predicted_genre: str
    probabilities_supported: bool
    class_probabilities: dict[str, float] | None = Field(
        description="Only present for estimators with predict_proba; not calibrated confidence."
    )
    probability_note: str


class UploadedFileInfo(BaseModel):
    filename: str
    size_bytes: int
    content_type: str | None


class PredictResponse(BaseModel):
    analysis_id: UUID | None = Field(
        default=None,
        description="Saved history record UUID. Successful API responses always include it.",
    )
    filename: str
    uploaded_file: UploadedFileInfo
    features_extracted: int
    predictions_scope: str = Field(
        default="first_window",
        description="The legacy predictions field below describes only the first analyzed window.",
    )
    predictions: dict[str, ModelPredictionResponse]
    window_duration_seconds: float
    hop_duration_seconds: float
    windows_analyzed: int
    windows: list[dict[str, object]]
    consensus: bool
    vote_counts: dict[str, int]
    total_votes: int
    final_genre: str | None = Field(
        description="Track-level genre only when one genre receives strictly more than half of all model-window votes."
    )
    agreement_score: float | None = Field(
        description="Percentage of valid model-window votes for final_genre; null without strict majority. Not calibrated confidence."
    )
    leading_vote_share: float | None = Field(
        description="Percentage of votes for the leading genre, even when no strict-majority result is declared."
    )
    model_stability: dict[str, dict[str, object]]
    agreement_label: str = "Model-window agreement"
    agreement_disclaimer: str = (
        "Agreement is the share of model-window votes for a genre, not calibrated confidence or probability of correctness."
    )
    probability_disclaimer: str = (
        "Estimator probability outputs are not calibrated confidence scores."
    )


class HistoryListItem(BaseModel):
    analysis_id: UUID
    filename: str
    created_at: datetime
    consensus: bool
    final_genre: str | None
    agreement_score: float | None
    leading_vote_share: float | None
    windows_analyzed: int
    total_votes: int


class HistoryListResponse(BaseModel):
    items: list[HistoryListItem]
    total: int
    limit: int
    offset: int


class HistoryDetailResponse(PredictResponse):
    created_at: datetime
