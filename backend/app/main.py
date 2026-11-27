"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import router
from backend.app.config import CORS_ORIGINS
from backend.app.database.session import check_database_readiness, create_database_runtime
from ml.prediction_service import GenrePredictionService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load models and verify database readiness when the API starts."""
    database_runtime = None
    try:
        database_runtime = create_database_runtime()
        if database_runtime is None:
            app.state.database_ready = False
            app.state.database_engine = None
            app.state.db_session_factory = None
            logger.warning("DATABASE_URL is not configured; prediction persistence is unavailable.")
        else:
            app.state.database_engine = database_runtime.engine
            app.state.db_session_factory = database_runtime.session_factory
            app.state.database_ready = check_database_readiness(database_runtime.engine)
            if app.state.database_ready:
                logger.info("Connected to the configured analysis-history database.")
            else:
                logger.warning("Database startup probe failed; readiness will be retried on health and prediction requests.")
    except Exception:
        app.state.database_ready = False
        app.state.database_engine = None
        app.state.db_session_factory = None
        logger.exception("Could not connect to the analysis-history database.")

    try:
        app.state.prediction_service = GenrePredictionService()
        app.state.model_load_error = None
        logger.info("Loaded all genre prediction models.")
    except Exception as exc:
        app.state.prediction_service = None
        app.state.model_load_error = str(exc)
        logger.exception("Could not load the saved prediction models.")
    try:
        yield
    finally:
        if database_runtime is not None:
            database_runtime.engine.dispose()


app = FastAPI(
    title="Music Genre Classification API",
    description=(
        "Upload audio and compare predictions from four pre-trained GTZAN genre classifiers. "
        "The returned model probability values are not calibrated confidence scores."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)
app.include_router(router)
