"""Create normalized analysis history tables.

Revision ID: 0001_analysis_history
Revises:
Create Date: 2026-11-27
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_analysis_history"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MODEL_KEYS_SQL = "'knn', 'svm', 'decision_tree', 'logistic_regression'"


def upgrade() -> None:
    op.create_table(
        "analysis_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.Text(), nullable=False),
        sa.Column("uploaded_file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("features_extracted", sa.SmallInteger(), nullable=False),
        sa.Column("predictions_scope", sa.Text(), nullable=False),
        sa.Column("window_duration_seconds", sa.Double(), nullable=False),
        sa.Column("hop_duration_seconds", sa.Double(), nullable=False),
        sa.Column("windows_analyzed", sa.Integer(), nullable=False),
        sa.Column("total_votes", sa.Integer(), nullable=False),
        sa.Column("consensus", sa.Boolean(), nullable=False),
        sa.Column("final_genre", sa.Text(), nullable=True),
        sa.Column("agreement_score", sa.Double(), nullable=True),
        sa.Column("leading_vote_share", sa.Double(), nullable=True),
        sa.Column("agreement_label", sa.Text(), nullable=False),
        sa.Column("agreement_disclaimer", sa.Text(), nullable=False),
        sa.Column("probability_disclaimer", sa.Text(), nullable=False),
        sa.CheckConstraint("uploaded_file_size_bytes > 0", name="ck_analysis_file_size_positive"),
        sa.CheckConstraint("features_extracted > 0", name="ck_analysis_features_positive"),
        sa.CheckConstraint("windows_analyzed >= 1", name="ck_analysis_windows_positive"),
        sa.CheckConstraint("total_votes >= 1", name="ck_analysis_votes_positive"),
        sa.CheckConstraint("window_duration_seconds > 0", name="ck_analysis_window_duration_positive"),
        sa.CheckConstraint(
            "hop_duration_seconds > 0 AND hop_duration_seconds <= window_duration_seconds",
            name="ck_analysis_hop_range",
        ),
        sa.CheckConstraint(
            "agreement_score IS NULL OR (agreement_score >= 0 AND agreement_score <= 100)",
            name="ck_analysis_agreement_range",
        ),
        sa.CheckConstraint(
            "leading_vote_share IS NULL OR (leading_vote_share >= 0 AND leading_vote_share <= 100)",
            name="ck_analysis_leading_share_range",
        ),
        sa.CheckConstraint(
            "(consensus AND final_genre IS NOT NULL AND agreement_score IS NOT NULL) OR "
            "(NOT consensus AND final_genre IS NULL AND agreement_score IS NULL)",
            name="ck_analysis_consensus_values",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_analysis_history"),
    )
    op.create_index(
        "ix_analysis_history_created_at_desc",
        "analysis_history",
        [sa.text("created_at DESC")],
        unique=False,
    )

    op.create_table(
        "analysis_windows",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("window_index", sa.Integer(), nullable=False),
        sa.Column("start_sample", sa.BigInteger(), nullable=False),
        sa.Column("end_sample", sa.BigInteger(), nullable=False),
        sa.Column("sample_count", sa.BigInteger(), nullable=False),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("end_aligned", sa.Boolean(), nullable=False),
        sa.Column("overlap_with_previous_samples", sa.BigInteger(), nullable=False),
        sa.Column("overlap_with_previous_seconds", sa.Double(), nullable=False),
        sa.Column("overlaps_previous", sa.Boolean(), nullable=False),
        sa.CheckConstraint("window_index >= 1", name="ck_window_index_positive"),
        sa.CheckConstraint("start_sample >= 0", name="ck_window_start_sample_nonnegative"),
        sa.CheckConstraint("end_sample > start_sample", name="ck_window_bounds_valid"),
        sa.CheckConstraint("sample_count = end_sample - start_sample", name="ck_window_sample_count_matches"),
        sa.CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_window_time_bounds_valid"),
        sa.CheckConstraint("overlap_with_previous_samples >= 0", name="ck_window_overlap_samples_nonnegative"),
        sa.CheckConstraint("overlap_with_previous_seconds >= 0", name="ck_window_overlap_seconds_nonnegative"),
        sa.CheckConstraint(
            "overlaps_previous = (overlap_with_previous_samples > 0)",
            name="ck_window_overlap_flag_matches",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["analysis_history.id"], name="fk_analysis_windows_analysis_id_analysis_history", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_analysis_windows"),
        sa.UniqueConstraint("analysis_id", "window_index", name="uq_analysis_window_index"),
    )

    op.create_table(
        "analysis_model_outputs",
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_key", sa.String(length=32), nullable=False),
        sa.Column("probabilities_supported", sa.Boolean(), nullable=False),
        sa.Column("class_probabilities", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("probability_note", sa.Text(), nullable=False),
        sa.CheckConstraint(f"model_key IN ({MODEL_KEYS_SQL})", name="ck_analysis_model_output_key"),
        sa.CheckConstraint(
            "(model_key = 'svm' AND probabilities_supported = FALSE AND class_probabilities IS NULL) OR "
            "(model_key <> 'svm' AND probabilities_supported = TRUE AND class_probabilities IS NOT NULL)",
            name="ck_analysis_model_probability_support",
        ),
        sa.CheckConstraint(
            "class_probabilities IS NULL OR jsonb_typeof(class_probabilities) = 'object'",
            name="ck_analysis_class_probabilities_object",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["analysis_history.id"], name="fk_analysis_model_outputs_analysis_id_analysis_history", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("analysis_id", "model_key", name="pk_analysis_model_outputs"),
    )

    op.create_table(
        "analysis_window_predictions",
        sa.Column("window_id", sa.BigInteger(), nullable=False),
        sa.Column("model_key", sa.String(length=32), nullable=False),
        sa.Column("predicted_genre", sa.Text(), nullable=False),
        sa.CheckConstraint(f"model_key IN ({MODEL_KEYS_SQL})", name="ck_window_prediction_model_key"),
        sa.CheckConstraint("length(predicted_genre) > 0", name="ck_window_prediction_genre_nonempty"),
        sa.ForeignKeyConstraint(
            ["window_id"], ["analysis_windows.id"], name="fk_analysis_window_predictions_window_id_analysis_windows", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("window_id", "model_key", name="pk_analysis_window_predictions"),
    )


def downgrade() -> None:
    op.drop_table("analysis_window_predictions")
    op.drop_table("analysis_model_outputs")
    op.drop_table("analysis_windows")
    op.drop_index("ix_analysis_history_created_at_desc", table_name="analysis_history")
    op.drop_table("analysis_history")
