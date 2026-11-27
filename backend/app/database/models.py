"""SQLAlchemy 2 ORM tables for immutable analysis history records."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


MODEL_KEYS = ("knn", "svm", "decision_tree", "logistic_regression")
MODEL_KEYS_SQL = "'knn', 'svm', 'decision_tree', 'logistic_regression'"


class Base(DeclarativeBase):
    pass


class AnalysisHistory(Base):
    __tablename__ = "analysis_history"
    __table_args__ = (
        CheckConstraint("uploaded_file_size_bytes > 0", name="ck_analysis_file_size_positive"),
        CheckConstraint("features_extracted > 0", name="ck_analysis_features_positive"),
        CheckConstraint("windows_analyzed >= 1", name="ck_analysis_windows_positive"),
        CheckConstraint("total_votes >= 1", name="ck_analysis_votes_positive"),
        CheckConstraint("window_duration_seconds > 0", name="ck_analysis_window_duration_positive"),
        CheckConstraint(
            "hop_duration_seconds > 0 AND hop_duration_seconds <= window_duration_seconds",
            name="ck_analysis_hop_range",
        ),
        CheckConstraint(
            "agreement_score IS NULL OR (agreement_score >= 0 AND agreement_score <= 100)",
            name="ck_analysis_agreement_range",
        ),
        CheckConstraint(
            "leading_vote_share IS NULL OR (leading_vote_share >= 0 AND leading_vote_share <= 100)",
            name="ck_analysis_leading_share_range",
        ),
        CheckConstraint(
            "(consensus AND final_genre IS NOT NULL AND agreement_score IS NOT NULL) OR "
            "(NOT consensus AND final_genre IS NULL AND agreement_score IS NULL)",
            name="ck_analysis_consensus_values",
        ),
        Index("ix_analysis_history_created_at_desc", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    features_extracted: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    predictions_scope: Mapped[str] = mapped_column(Text, nullable=False)
    window_duration_seconds: Mapped[float] = mapped_column(Double, nullable=False)
    hop_duration_seconds: Mapped[float] = mapped_column(Double, nullable=False)
    windows_analyzed: Mapped[int] = mapped_column(Integer, nullable=False)
    total_votes: Mapped[int] = mapped_column(Integer, nullable=False)
    consensus: Mapped[bool] = mapped_column(Boolean, nullable=False)
    final_genre: Mapped[str | None] = mapped_column(Text, nullable=True)
    agreement_score: Mapped[float | None] = mapped_column(Double, nullable=True)
    leading_vote_share: Mapped[float | None] = mapped_column(Double, nullable=True)
    agreement_label: Mapped[str] = mapped_column(Text, nullable=False)
    agreement_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    probability_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)

    windows: Mapped[list["AnalysisWindow"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True
    )
    model_outputs: Mapped[list["AnalysisModelOutput"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True
    )


class AnalysisWindow(Base):
    __tablename__ = "analysis_windows"
    __table_args__ = (
        UniqueConstraint("analysis_id", "window_index", name="uq_analysis_window_index"),
        CheckConstraint("window_index >= 1", name="ck_window_index_positive"),
        CheckConstraint("start_sample >= 0", name="ck_window_start_sample_nonnegative"),
        CheckConstraint("end_sample > start_sample", name="ck_window_bounds_valid"),
        CheckConstraint("sample_count = end_sample - start_sample", name="ck_window_sample_count_matches"),
        CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_window_time_bounds_valid"),
        CheckConstraint("overlap_with_previous_samples >= 0", name="ck_window_overlap_samples_nonnegative"),
        CheckConstraint("overlap_with_previous_seconds >= 0", name="ck_window_overlap_seconds_nonnegative"),
        CheckConstraint(
            "overlaps_previous = (overlap_with_previous_samples > 0)",
            name="ck_window_overlap_flag_matches",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False
    )
    window_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_sample: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_sample: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sample_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Double, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Double, nullable=False)
    end_aligned: Mapped[bool] = mapped_column(Boolean, nullable=False)
    overlap_with_previous_samples: Mapped[int] = mapped_column(BigInteger, nullable=False)
    overlap_with_previous_seconds: Mapped[float] = mapped_column(Double, nullable=False)
    overlaps_previous: Mapped[bool] = mapped_column(Boolean, nullable=False)

    analysis: Mapped[AnalysisHistory] = relationship(back_populates="windows")
    predictions: Mapped[list["AnalysisWindowPrediction"]] = relationship(
        back_populates="window", cascade="all, delete-orphan", passive_deletes=True
    )


class AnalysisWindowPrediction(Base):
    __tablename__ = "analysis_window_predictions"
    __table_args__ = (
        CheckConstraint(f"model_key IN ({MODEL_KEYS_SQL})", name="ck_window_prediction_model_key"),
        CheckConstraint("length(predicted_genre) > 0", name="ck_window_prediction_genre_nonempty"),
    )

    window_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analysis_windows.id", ondelete="CASCADE"), primary_key=True
    )
    model_key: Mapped[str] = mapped_column(String(32), primary_key=True)
    predicted_genre: Mapped[str] = mapped_column(Text, nullable=False)

    window: Mapped[AnalysisWindow] = relationship(back_populates="predictions")


class AnalysisModelOutput(Base):
    __tablename__ = "analysis_model_outputs"
    __table_args__ = (
        CheckConstraint(f"model_key IN ({MODEL_KEYS_SQL})", name="ck_analysis_model_output_key"),
        CheckConstraint(
            "(model_key = 'svm' AND probabilities_supported = FALSE AND class_probabilities IS NULL) OR "
            "(model_key <> 'svm' AND probabilities_supported = TRUE AND class_probabilities IS NOT NULL)",
            name="ck_analysis_model_probability_support",
        ),
        CheckConstraint(
            "class_probabilities IS NULL OR jsonb_typeof(class_probabilities) = 'object'",
            name="ck_analysis_class_probabilities_object",
        ),
    )

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("analysis_history.id", ondelete="CASCADE"), primary_key=True
    )
    model_key: Mapped[str] = mapped_column(String(32), primary_key=True)
    probabilities_supported: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Map Python None to SQL NULL (rather than the JSONB literal `null`).
    # This matches the table constraint requiring SVM probabilities to be NULL.
    class_probabilities: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True), nullable=True
    )
    probability_note: Mapped[str] = mapped_column(Text, nullable=False)

    analysis: Mapped[AnalysisHistory] = relationship(back_populates="model_outputs")
