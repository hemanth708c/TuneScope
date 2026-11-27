from __future__ import annotations

import os
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.app.database.config import DatabaseConfigurationError, get_database_url
from backend.app.database.models import (
    AnalysisHistory,
    AnalysisModelOutput,
    AnalysisWindow,
    AnalysisWindowPrediction,
    Base,
)
from backend.app.database.repository import persist_analysis
from backend.app.database.session import check_database_readiness, create_database_runtime
from backend.app.schemas import (
    ModelPredictionResponse,
    PredictResponse,
    UploadedFileInfo,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
def sample_response(*, consensus: bool = True) -> PredictResponse:
    predictions = {
        "knn": ModelPredictionResponse(
            predicted_genre="rock", probabilities_supported=True,
            class_probabilities={"rock": 0.7, "jazz": 0.3}, probability_note="Model probabilities.",
        ),
        "svm": ModelPredictionResponse(
            predicted_genre="rock", probabilities_supported=False,
            class_probabilities=None, probability_note="No predict_proba.",
        ),
        "decision_tree": ModelPredictionResponse(
            predicted_genre="jazz", probabilities_supported=True,
            class_probabilities={"jazz": 0.8, "rock": 0.2}, probability_note="Model probabilities.",
        ),
        "logistic_regression": ModelPredictionResponse(
            predicted_genre="rock", probabilities_supported=True,
            class_probabilities={"rock": 0.6, "jazz": 0.4}, probability_note="Model probabilities.",
        ),
    }
    first_window = {
        "window_index": 1, "start_sample": 0, "end_sample": 661794,
        "sample_count": 661794, "start_seconds": 0.0,
        "end_seconds": 30.0133333333, "end_aligned": False,
        "overlap_with_previous_samples": 0, "overlap_with_previous_seconds": 0.0,
        "overlaps_previous": False,
        "predictions": {"knn": "rock", "svm": "rock", "decision_tree": "jazz", "logistic_regression": "rock"},
    }
    second_window = {
        **first_window, "window_index": 2, "start_sample": 330750,
        "end_sample": 992544, "start_seconds": 15.0,
        "end_seconds": 45.0133333333, "end_aligned": True,
        "overlap_with_previous_samples": 331044,
        "overlap_with_previous_seconds": 15.0133333333, "overlaps_previous": True,
        "predictions": {"knn": "jazz", "svm": "rock", "decision_tree": "jazz", "logistic_regression": "rock"},
    }
    return PredictResponse(
        filename="test.wav",
        uploaded_file=UploadedFileInfo(filename="test.wav", size_bytes=1024, content_type="audio/wav"),
        features_extracted=58, predictions_scope="first_window", predictions=predictions,
        window_duration_seconds=30.0133333333, hop_duration_seconds=15.0,
        windows_analyzed=2, windows=[first_window, second_window],
        consensus=consensus,
        vote_counts={"rock": 5, "jazz": 3} if consensus else {"rock": 4, "jazz": 4},
        total_votes=8,
        final_genre="rock" if consensus else None,
        agreement_score=62.5 if consensus else None,
        leading_vote_share=62.5 if consensus else 50.0, model_stability={},
        agreement_label="Model-window agreement",
        agreement_disclaimer="Agreement is not calibrated confidence.",
        probability_disclaimer="Estimator probability outputs are not calibrated confidence scores.",
    )


class MemorySession:
    """Small deterministic session double for transaction mapping tests."""

    def __init__(self, *, fail_on_commit: bool = False):
        self.objects = []
        self.next_window_id = 100
        self.fail_on_commit = fail_on_commit
        self.rolled_back = False
        self.closed = False

    def add(self, value):
        self.objects.append(value)

    def flush(self):
        for value in self.objects:
            if isinstance(value, AnalysisWindow) and value.id is None:
                value.id = self.next_window_id
                self.next_window_id += 1

    def commit(self):
        if self.fail_on_commit:
            raise RuntimeError("simulated commit failure")

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class DatabaseConfigTests(unittest.TestCase):
    def test_database_url_is_required_and_uses_psycopg3(self):
        with patch.dict(os.environ, {}, clear=True), patch(
            "backend.app.database.config.load_dotenv"
        ):
            with self.assertRaises(DatabaseConfigurationError):
                get_database_url(required=True)
            self.assertIsNone(get_database_url(required=False))

        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://example:secret@localhost/music_test"}):
            url = get_database_url()
        self.assertEqual(url.drivername, "postgresql+psycopg")
        self.assertNotIn("secret", str(url))

    def test_non_postgresql_database_url_is_rejected(self):
        with patch.dict(os.environ, {"DATABASE_URL": "sqlite:///not-allowed.db"}):
            with self.assertRaises(DatabaseConfigurationError):
                get_database_url()

    def test_runtime_creation_does_not_connect_until_readiness_is_checked(self):
        engine = MagicMock()
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql+psycopg://test:test@localhost/testdb"}):
            with patch("backend.app.database.session.create_engine", return_value=engine) as create_engine:
                runtime = create_database_runtime()
        create_engine.assert_called_once()
        engine.connect.assert_not_called()
        self.assertIsNotNone(runtime)

    def test_readiness_check_succeeds_when_select_one_succeeds(self):
        engine = MagicMock()
        connection = engine.connect.return_value.__enter__.return_value
        self.assertTrue(check_database_readiness(engine))
        connection.execute.assert_called_once()

    def test_readiness_check_fails_cleanly_when_connection_fails(self):
        engine = MagicMock()
        engine.connect.side_effect = RuntimeError("unavailable")
        self.assertFalse(check_database_readiness(engine))
        engine.dispose.assert_not_called()

    def test_missing_database_url_does_not_create_engine(self):
        with patch.dict(os.environ, {}, clear=True), patch(
            "backend.app.database.config.load_dotenv"
        ):
            with patch("backend.app.database.session.create_engine") as create_engine:
                self.assertIsNone(create_database_runtime())
        create_engine.assert_not_called()


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.session = MemorySession()

    def test_persists_consensus_header_windows_model_votes_and_svm_null(self):
        analysis_id = persist_analysis(sample_response(consensus=True), lambda: self.session)
        self.assertIsInstance(analysis_id, uuid.UUID)
        history = next(obj for obj in self.session.objects if isinstance(obj, AnalysisHistory))
        windows = [obj for obj in self.session.objects if isinstance(obj, AnalysisWindow)]
        votes = [obj for obj in self.session.objects if isinstance(obj, AnalysisWindowPrediction)]
        outputs = [obj for obj in self.session.objects if isinstance(obj, AnalysisModelOutput)]

        self.assertEqual(history.id, analysis_id)
        self.assertTrue(history.consensus)
        self.assertEqual(history.final_genre, "rock")
        self.assertEqual(history.agreement_score, 62.5)
        self.assertEqual(len(windows), 2)
        self.assertEqual(len(votes), 8)
        self.assertEqual(len(outputs), 4)
        self.assertEqual(sum(v.model_key == "knn" for v in votes), 2)
        svm_output = next(row for row in outputs if row.model_key == "svm")
        self.assertFalse(svm_output.probabilities_supported)
        self.assertIsNone(svm_output.class_probabilities)
        self.assertTrue(self.session.closed)

    def test_persists_no_consensus_with_nullable_genre_and_agreement(self):
        persist_analysis(sample_response(consensus=False), lambda: self.session)
        history = next(obj for obj in self.session.objects if isinstance(obj, AnalysisHistory))
        self.assertFalse(history.consensus)
        self.assertIsNone(history.final_genre)
        self.assertIsNone(history.agreement_score)
        self.assertEqual(history.leading_vote_share, 50.0)

    def test_commit_failure_rolls_back_and_closes_session(self):
        self.session.fail_on_commit = True
        with self.assertRaisesRegex(RuntimeError, "simulated commit failure"):
            persist_analysis(sample_response(), lambda: self.session)
        self.assertTrue(self.session.rolled_back)
        self.assertTrue(self.session.closed)

    def test_all_foreign_keys_use_database_cascade(self):
        expected_tables = {
            "analysis_windows": "analysis_history",
            "analysis_model_outputs": "analysis_history",
            "analysis_window_predictions": "analysis_windows",
        }
        for table_name, target in expected_tables.items():
            table = Base.metadata.tables[table_name]
            foreign_keys = [fk for fk in table.foreign_keys if fk.column.table.name == target]
            self.assertTrue(foreign_keys)
            self.assertTrue(all(fk.ondelete == "CASCADE" for fk in foreign_keys))


class MigrationCompilationTests(unittest.TestCase):
    def run_offline_migration(self, command: str, revision: str) -> str:
        env = os.environ.copy()
        env["DATABASE_URL"] = "postgresql+psycopg://offline:offline@127.0.0.1/music_history_test"
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", command, revision, "--sql"],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_upgrade_and_downgrade_migrations_compile_without_database_connection(self):
        upgrade_sql = self.run_offline_migration("upgrade", "head")
        self.assertIn("CREATE TABLE analysis_history", upgrade_sql)
        self.assertIn("CREATE TABLE analysis_windows", upgrade_sql)
        self.assertIn("CREATE TABLE analysis_window_predictions", upgrade_sql)
        self.assertIn("CREATE TABLE analysis_model_outputs", upgrade_sql)
        self.assertIn("ON DELETE CASCADE", upgrade_sql)
        self.assertIn("CREATE INDEX ix_analysis_history_created_at_desc", upgrade_sql)

        downgrade_sql = self.run_offline_migration("downgrade", "head:base")
        self.assertIn("DROP TABLE analysis_window_predictions", downgrade_sql)
        self.assertIn("DROP TABLE analysis_model_outputs", downgrade_sql)
        self.assertIn("DROP TABLE analysis_windows", downgrade_sql)
        self.assertIn("DROP TABLE analysis_history", downgrade_sql)


if __name__ == "__main__":
    unittest.main()
