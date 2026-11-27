import io
import unittest
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from ml.prediction_service import ModelPrediction
from backend.app.schemas import (
    HistoryListItem,
    HistoryListResponse,
    HistoryDetailResponse,
    ModelPredictionResponse,
    PredictResponse,
    UploadedFileInfo,
)


GENRES = ["Blues", "Classical", "Country", "Disco", "Hiphop", "Jazz", "Metal", "Pop", "Reggae", "Rock"]


class FakePredictionService:
    def __init__(self):
        self.calls = 0
        self.models = {name: SimpleNamespace(classes_=GENRES) for name in (
            "knn", "svm", "decision_tree", "logistic_regression"
        )}

    def predict_all(self, features):
        self.calls += 1
        return {
            "knn": ModelPrediction("Rock", {"Rock": 0.7}),
            "svm": ModelPrediction("Rock", None),
            "decision_tree": ModelPrediction("Jazz", {"Jazz": 0.6}),
            "logistic_regression": ModelPrediction("Rock", {"Rock": 0.8}),
        }


def wav_bytes(duration_seconds=30.1):
    samples = int(22_050 * duration_seconds)
    audio = np.zeros(samples, dtype=np.float32)
    target = io.BytesIO()
    sf.write(target, audio, 22_050, format="WAV")
    return target.getvalue()


def history_detail(consensus=True):
    genres = ["Blues", "Classical", "Country", "Disco", "Hiphop", "Jazz", "Metal", "Pop", "Reggae", "Rock"]
    labels = {"knn": "Rock", "svm": "Rock", "decision_tree": "Jazz", "logistic_regression": "Rock"}
    outputs = {
        "knn": ModelPredictionResponse(predicted_genre="Rock", probabilities_supported=True, class_probabilities={"Rock": 0.7}, probability_note="Model output."),
        "svm": ModelPredictionResponse(predicted_genre="Rock", probabilities_supported=False, class_probabilities=None, probability_note="SVM has no predict_proba."),
        "decision_tree": ModelPredictionResponse(predicted_genre="Jazz", probabilities_supported=True, class_probabilities={"Jazz": 0.8}, probability_note="Model output."),
        "logistic_regression": ModelPredictionResponse(predicted_genre="Rock", probabilities_supported=True, class_probabilities={"Rock": 0.6}, probability_note="Model output."),
    }
    votes = {genre: 0 for genre in genres}
    votes["Rock"] = 3
    votes["Jazz"] = 1
    if not consensus:
        votes["Rock"] = 2
        votes["Jazz"] = 2
    return HistoryDetailResponse(
        analysis_id=uuid.uuid4(), filename="saved.wav",
        created_at=datetime.now(timezone.utc),
        uploaded_file=UploadedFileInfo(filename="saved.wav", size_bytes=1000, content_type="audio/wav"),
        features_extracted=58, predictions_scope="first_window", predictions=outputs,
        window_duration_seconds=30.0133333, hop_duration_seconds=15.0,
        windows_analyzed=1,
        windows=[{
            "window_index": 1, "start_sample": 0, "end_sample": 661794,
            "sample_count": 661794, "start_seconds": 0.0,
            "end_seconds": 30.0133333, "end_aligned": True,
            "overlap_with_previous_samples": 0, "overlap_with_previous_seconds": 0.0,
            "overlaps_previous": False, "predictions": labels,
        }],
        consensus=consensus, vote_counts=votes, total_votes=4,
        final_genre="Rock" if consensus else None,
        agreement_score=75.0 if consensus else None,
        leading_vote_share=75.0 if consensus else 50.0,
        model_stability={}, agreement_label="Model-window agreement",
        agreement_disclaimer="Not calibrated confidence.",
        probability_disclaimer="Estimator outputs are not calibrated confidence scores.",
    )


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.service = FakePredictionService()
        self.main_patch = patch("backend.app.main.GenrePredictionService", return_value=self.service)
        self.main_patch.start()
        self.feature_patch = patch(
            "backend.app.services.extract_features_from_array",
            return_value={f"feature_{i}": float(i) for i in range(58)},
        )
        self.feature_patch.start()
        self.persistence_patch = patch(
            "backend.app.api.routes.persist_analysis", return_value=uuid.uuid4()
        )
        self.persistence_patch.start()
        self.history_list_patch = patch(
            "backend.app.api.routes.list_analyses",
            return_value=HistoryListResponse(items=[], total=0, limit=20, offset=0),
        )
        self.history_list_patch.start()
        self.history_detail_patch = patch(
            "backend.app.api.routes.get_analysis_detail", return_value=None
        )
        self.history_detail_patch.start()
        self.history_delete_patch = patch(
            "backend.app.api.routes.delete_analysis", return_value=False
        )
        self.history_delete_patch.start()
        self.readiness_patch = patch(
            "backend.app.api.routes.check_database_readiness", return_value=True
        )
        self.readiness_patch.start()
        from backend.app.main import app
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()
        app.state.database_ready = True
        app.state.database_engine = object()
        app.state.db_session_factory = lambda: None

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.feature_patch.stop()
        self.persistence_patch.stop()
        self.history_list_patch.stop()
        self.history_detail_patch.stop()
        self.history_delete_patch.stop()
        self.readiness_patch.stop()
        self.main_patch.stop()

    def test_metadata_endpoints_and_health(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(len(self.client.get("/api/models").json()["models"]), 4)
        self.assertEqual(len(self.client.get("/api/genres").json()["genres"]), 10)

    def test_health_reports_degraded_when_database_is_unavailable(self):
        from backend.app.main import app
        with patch("backend.app.api.routes.check_database_readiness", return_value=False):
            response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()["detail"]["database_ready"])
        self.assertFalse(app.state.database_ready)
        recovered = self.client.get("/api/health")
        self.assertEqual(recovered.status_code, 200)
        self.assertTrue(recovered.json()["database_ready"])

    def test_prediction_returns_windows_consensus_and_legacy_first_window_results(self):
        response = self.client.post(
            "/api/predict", files={"file": ("sample.wav", wav_bytes(), "audio/wav")}
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["predictions_scope"], "first_window")
        self.assertIsNotNone(result["analysis_id"])
        self.assertEqual(result["uploaded_file"]["size_bytes"], len(wav_bytes()))
        self.assertEqual(len(result["predictions"]), 4)
        self.assertEqual(result["predictions"]["svm"]["probabilities_supported"], False)
        self.assertEqual(result["windows_analyzed"], 2)
        self.assertEqual(self.service.calls, 2)
        self.assertEqual(result["total_votes"], 8)
        self.assertTrue(result["consensus"])
        self.assertEqual(result["final_genre"], "Rock")
        self.assertEqual(result["agreement_score"], 75.0)
        self.assertEqual(result["windows"][-1]["end_sample"], result["windows"][-1]["sample_count"] + result["windows"][-1]["start_sample"])

    def test_invalid_extension_and_signature_are_rejected(self):
        self.assertEqual(
            self.client.post("/api/predict", files={"file": ("bad.txt", b"x", "text/plain")}).status_code,
            415,
        )
        response = self.client.post(
            "/api/predict", files={"file": ("bad.wav", b"not a wav file", "audio/wav")}
        )
        self.assertEqual(response.status_code, 400)

    def test_too_short_audio_is_rejected(self):
        response = self.client.post(
            "/api/predict", files={"file": ("short.wav", wav_bytes(10), "audio/wav")}
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("too short", response.json()["detail"])

    def test_persistence_failure_is_not_returned_as_a_successful_prediction(self):
        with patch("backend.app.api.routes.persist_analysis", side_effect=RuntimeError("database unavailable")):
            response = self.client.post(
                "/api/predict", files={"file": ("sample.wav", wav_bytes(), "audio/wav")}
            )
        self.assertEqual(response.status_code, 500)
        self.assertIn("could not be saved", response.json()["detail"])

    def test_history_list_pagination_and_consensus_states(self):
        records = HistoryListResponse(
            items=[
                HistoryListItem(
                    analysis_id=uuid.uuid4(), filename="rock.wav",
                    created_at=datetime.now(timezone.utc), consensus=True,
                    final_genre="Rock", agreement_score=75.0,
                    leading_vote_share=75.0, windows_analyzed=3, total_votes=12,
                ),
                HistoryListItem(
                    analysis_id=uuid.uuid4(), filename="mix.mp3",
                    created_at=datetime.now(timezone.utc), consensus=False,
                    final_genre=None, agreement_score=None,
                    leading_vote_share=50.0, windows_analyzed=2, total_votes=8,
                ),
            ],
            total=12, limit=2, offset=4,
        )
        with patch("backend.app.api.routes.list_analyses", return_value=records) as list_mock:
            response = self.client.get("/api/history?limit=2&offset=4")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 12)
        self.assertIsNone(response.json()["items"][1]["final_genre"])
        self.assertIsNone(response.json()["items"][1]["agreement_score"])
        list_mock.assert_called_once_with(self.client.app.state.db_session_factory, limit=2, offset=4)

    def test_history_list_rejects_invalid_pagination(self):
        self.assertEqual(self.client.get("/api/history?limit=0").status_code, 422)
        self.assertEqual(self.client.get("/api/history?limit=101").status_code, 422)
        self.assertEqual(self.client.get("/api/history?offset=-1").status_code, 422)

    def test_history_detail_returns_consensus_and_no_consensus_records(self):
        analysis_id = uuid.uuid4()
        for consensus in (True, False):
            detail = history_detail(consensus)
            with patch("backend.app.api.routes.get_analysis_detail", return_value=detail):
                response = self.client.get(f"/api/history/{analysis_id}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["consensus"], consensus)
            self.assertEqual(response.json()["predictions"]["svm"]["class_probabilities"], None)
            if not consensus:
                self.assertIsNone(response.json()["final_genre"])
                self.assertIsNone(response.json()["agreement_score"])

    def test_history_detail_unknown_and_malformed_ids(self):
        self.assertEqual(self.client.get(f"/api/history/{uuid.uuid4()}").status_code, 404)
        self.assertEqual(self.client.get("/api/history/not-a-uuid").status_code, 422)

    def test_history_delete_success_and_missing_record(self):
        analysis_id = uuid.uuid4()
        with patch("backend.app.api.routes.delete_analysis", return_value=True) as delete_mock:
            response = self.client.delete(f"/api/history/{analysis_id}")
        self.assertEqual(response.status_code, 204)
        delete_mock.assert_called_once_with(self.client.app.state.db_session_factory, analysis_id)
        self.assertEqual(self.client.delete(f"/api/history/{analysis_id}").status_code, 404)

    def test_cors_allows_history_delete_requests(self):
        response = self.client.options(
            f"/api/history/{uuid.uuid4()}",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "DELETE",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("DELETE", response.headers["access-control-allow-methods"])


if __name__ == "__main__":
    unittest.main()
