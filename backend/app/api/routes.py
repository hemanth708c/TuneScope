"""Versioned API endpoints for health, model metadata, and audio prediction."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from ml.prediction_service import GenrePredictionService, MODEL_FILES

from backend.app.config import MAX_UPLOAD_BYTES
from backend.app.database.repository import (
    delete_analysis,
    get_analysis_detail,
    list_analyses,
    persist_analysis,
)
from backend.app.database.session import check_database_readiness
from backend.app.schemas import (
    GenresResponse,
    HistoryDetailResponse,
    HealthResponse,
    HistoryListResponse,
    ModelInfo,
    ModelsResponse,
    PredictResponse,
)
from backend.app.services import predict_upload

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)

DISPLAY_NAMES = {
    "knn": "KNN",
    "svm": "SVM",
    "decision_tree": "Decision Tree",
    "logistic_regression": "Logistic Regression",
}


def get_prediction_service(request: Request) -> GenrePredictionService:
    service = getattr(request.app.state, "prediction_service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="Prediction models are not available.")
    return service


def get_database_session_factory(request: Request) -> sessionmaker[Session]:
    factory = getattr(request.app.state, "db_session_factory", None)
    engine = getattr(request.app.state, "database_engine", None)
    database_ready = engine is not None and check_database_readiness(engine)
    request.app.state.database_ready = database_ready
    if not database_ready or factory is None:
        raise HTTPException(
            status_code=503,
            detail="Analysis history is unavailable because the database is not ready.",
        )
    return factory


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend and model readiness",
    tags=["status"],
)
def health(request: Request) -> HealthResponse:
    service = getattr(request.app.state, "prediction_service", None)
    loaded = list(service.models) if service is not None else []
    expected = list(MODEL_FILES)
    models_ready = service is not None and set(loaded) == set(expected)
    engine = getattr(request.app.state, "database_engine", None)
    database_ready = engine is not None and check_database_readiness(engine)
    request.app.state.database_ready = database_ready
    ready = models_ready and database_ready
    response = HealthResponse(
        status="healthy" if ready else "degraded",
        backend_ready=True,
        all_models_loaded=models_ready,
        database_ready=database_ready,
        loaded_models=loaded,
        expected_models=expected,
    )
    if not ready:
        raise HTTPException(status_code=503, detail=response.model_dump())
    return response


@router.get(
    "/models",
    response_model=ModelsResponse,
    summary="List the four available classifiers",
    tags=["metadata"],
)
def models(service: GenrePredictionService = Depends(get_prediction_service)) -> ModelsResponse:
    return ModelsResponse(
        models=[
            ModelInfo(
                name=DISPLAY_NAMES[name],
                probabilities_supported=hasattr(model, "predict_proba"),
                probability_note=(
                    "Model probabilities are not calibrated confidence."
                    if hasattr(model, "predict_proba")
                    else "The saved SVM does not provide predict_proba."
                ),
            )
            for name, model in service.models.items()
        ]
    )


@router.get(
    "/genres",
    response_model=GenresResponse,
    summary="List supported genre labels",
    tags=["metadata"],
)
def genres(service: GenrePredictionService = Depends(get_prediction_service)) -> GenresResponse:
    model = next(iter(service.models.values()))
    return GenresResponse(genres=[str(genre) for genre in model.classes_])


@router.get(
    "/history",
    response_model=HistoryListResponse,
    summary="List saved analyses",
    tags=["history"],
)
def history_list(
    session_factory: sessionmaker[Session] = Depends(get_database_session_factory),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
) -> HistoryListResponse:
    try:
        return list_analyses(session_factory, limit=limit, offset=offset)
    except Exception as exc:
        logger.exception("Could not read analysis history")
        raise HTTPException(status_code=500, detail="Could not load analysis history.") from exc


@router.get(
    "/history/{analysis_id}",
    response_model=HistoryDetailResponse,
    summary="Get a saved analysis and its detailed predictions",
    tags=["history"],
    responses={404: {"description": "Analysis ID was not found."}},
)
def history_detail(
    analysis_id: uuid.UUID,
    service: GenrePredictionService = Depends(get_prediction_service),
    session_factory: sessionmaker[Session] = Depends(get_database_session_factory),
) -> HistoryDetailResponse:
    genres = [str(genre) for genre in next(iter(service.models.values())).classes_]
    try:
        result = get_analysis_detail(session_factory, analysis_id, genres=genres)
    except Exception as exc:
        logger.exception("Could not reconstruct analysis %s", analysis_id)
        raise HTTPException(status_code=500, detail="Could not load the saved analysis details.") from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Analysis was not found.")
    return result


@router.delete(
    "/history/{analysis_id}",
    status_code=204,
    summary="Delete a saved analysis",
    tags=["history"],
    responses={404: {"description": "Analysis ID was not found."}},
)
def history_delete(
    analysis_id: uuid.UUID,
    session_factory: sessionmaker[Session] = Depends(get_database_session_factory),
) -> Response:
    try:
        deleted = delete_analysis(session_factory, analysis_id)
    except Exception as exc:
        logger.exception("Could not delete analysis %s", analysis_id)
        raise HTTPException(status_code=500, detail="Could not delete the saved analysis.") from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Analysis was not found.")
    return Response(status_code=204)


@router.post(
    "/predict",
    response_model=PredictResponse,
    summary="Predict genres from uploaded WAV or MP3 audio",
    description=(
        "Upload a WAV or MP3 file up to the configured size limit (20 MiB by default). "
        "The server analyzes full windows with a 30.013333-second duration (the median GTZAN "
        "training sample length), using a 15-second hop and one end-aligned final window where "
        "needed. Incomplete trailing audio is dropped; audio shorter than the minimum training "
        "sample length is rejected, and no zero-padding is applied. Track consensus is declared "
        "only when a genre receives strictly more than half of all valid model-window votes. "
        "The legacy predictions object describes the first window. Model probability outputs "
        "are not calibrated confidence, and the saved SVM has no predict_proba support. "
        "Successful analyses are saved in local PostgreSQL history; uploaded audio is not stored."
    ),
    tags=["prediction"],
    responses={
        400: {"description": "Empty upload or file signature does not match its extension."},
        415: {"description": "File extension is not WAV or MP3."},
        422: {"description": "Audio is too short, could not be decoded, or features could not be extracted."},
        413: {"description": "Upload exceeds byte limit or analysis would exceed the window limit."},
        500: {"description": "Prediction finished but could not be persisted atomically."},
        503: {"description": "Models or the analysis-history database are not available."},
    },
)
async def predict(
    service: GenrePredictionService = Depends(get_prediction_service),
    session_factory: sessionmaker[Session] = Depends(get_database_session_factory),
    file: UploadFile = File(..., description="WAV or MP3 audio file (maximum 20 MiB by default)"),
) -> PredictResponse:
    response = await predict_upload(file, service, max_upload_bytes=MAX_UPLOAD_BYTES)
    try:
        analysis_id = await run_in_threadpool(persist_analysis, response, session_factory)
    except Exception as exc:
        logger.exception("Could not persist completed analysis %r", response.filename)
        raise HTTPException(
            status_code=500,
            detail="Prediction completed, but the analysis could not be saved to history.",
        ) from exc
    return response.model_copy(update={"analysis_id": analysis_id})
