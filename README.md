# TuneScope - Music Genre Classification

TuneScope is a local, single-user web application for analyzing WAV and MP3 audio with four existing GTZAN-trained genre classifiers. The backend decodes audio, extracts the project's ordered 58-feature representation, predicts genres over overlapping windows, and stores analysis metadata and predictions in PostgreSQL. The React frontend presents predictions and saved history.

This document describes the implementation currently in this repository. It does not claim that a genre prediction is ground truth or that model probability outputs are calibrated confidence scores.

## What the application does

- Accepts WAV and MP3 uploads through the Analyze page, with drag-and-drop, browse, replacement, removal, loading and error states.
- Enforces a 20 MiB upload limit by default. The backend limit can be configured with `MAX_UPLOAD_BYTES`.
- Uses four saved Joblib estimators: KNN, SVM, Decision Tree and Logistic Regression.
- Extracts 58 ordered features using Librosa and evaluates audio in multiple windows for longer files.
- Shows per-window predictions, model stability, genre vote counts, track-level consensus and model-window agreement.
- Saves successful analysis metadata and predictions to PostgreSQL. Uploaded audio and extracted feature vectors are not persisted.
- Provides a History page with newest-first pagination, detail views and deletion.
- Provides Home and About pages describing the project.

## Supported genres

The saved models expose these ten labels: blues, classical, country, disco, hiphop, jazz, metal, pop, reggae and rock.

## Technology

| Area | Implementation |
| --- | --- |
| Frontend | React, TypeScript, Vite, React Router and CSS |
| API | Python, FastAPI, Pydantic and Uvicorn |
| Audio and inference | Librosa, SoundFile, NumPy, pandas and scikit-learn |
| Saved estimators | Joblib files in `ml/models/` |
| Persistence | PostgreSQL through SQLAlchemy and psycopg |
| Schema changes | Alembic |

The checked-in dependency files specify CPython 3.12.x (verified with 3.12.2), Node.js 22.12 or newer, and pinned Python packages. See `ml/requirements.txt`, `backend/requirements.txt` and `frontend/package.json` for exact versions.

## Repository layout

```text
Music_Genre_Classification_App/
|-- backend/
|   |-- app/
|   |   |-- api/routes.py          # FastAPI endpoints
|   |   |-- database/              # SQLAlchemy models, session and repository
|   |   |-- config.py              # Backend environment configuration
|   |   |-- main.py                # App setup, lifespan and CORS
|   |   |-- schemas.py             # Request/response schemas
|   |   |-- services.py            # Upload decode, prediction orchestration
|   |   `-- windowing.py           # Audio windows and vote summaries
|   |-- migrations/                # Alembic migration(s)
|   |-- tests/                     # API, database and windowing tests
|   |-- .env.example
|   |-- alembic.ini
|   `-- requirements.txt
|-- frontend/
|   |-- public/videos/             # Home page hero video
|   |-- src/components/            # Shared UI components
|   |-- src/pages/                 # Home, Predict, History and About
|   |-- src/services/api.ts        # HTTP client functions
|   |-- src/styles/                # Application styles
|   |-- src/types/                 # API and navigation types
|   |-- .env.example
|   `-- package.json
|-- ml/
|   |-- models/                    # Four saved Joblib estimators
|   |-- feature_extractor.py       # Ordered 58-feature extraction
|   |-- prediction_service.py      # Model loading and inference
|   |-- feature_validation_results_librosa_0_10_2.csv
|   `-- requirements*.txt
|-- design_reference/              # TuneScope design reference files
`-- README.md
```

## Prediction workflow

1. The frontend submits a multipart `file` field to `POST /api/predict`.
2. The backend checks the extension, file signature, byte limit and audio duration, then decodes audio to mono at 22,050 Hz.
3. The backend forms full audio windows and extracts the ordered features from each window.
4. The prediction service passes the same named feature columns to all four saved estimators. The KNN, SVM and Logistic Regression artifacts include their fitted `StandardScaler`; the Decision Tree artifact does not use a scaler.
5. Each model's genre vote for each window contributes one vote. A final genre is reported only if one genre has strictly more than half of all model-window votes.
6. If consensus exists, `agreement_score` is the percentage of valid votes for that genre. It is an agreement measure, not confidence or probability of correctness. Without a strict majority, `final_genre` and `agreement_score` are null; the leading vote share remains available.
7. Successful results, window metadata, window predictions and model outputs are saved in PostgreSQL. The response includes the saved `analysis_id`.

### Window policy

- Target window: 661,794 samples, or about 30.0133 seconds at 22,050 Hz. This is the median `length` value in the training CSV.
- Hop: 330,750 samples, or 15 seconds, producing overlapping windows.
- A final complete window is aligned to the end when needed. Any other incomplete trailing remainder is omitted.
- Audio at least 660,000 samples long but shorter than the target window is analyzed once at its natural length. It is not padded.
- Audio shorter than 660,000 samples is rejected. A preflight limit caps an analysis at 128 windows.
- The legacy top-level `predictions` object and its probabilities describe the first window only; `windows` contains the per-window genre labels.

These rules are implemented in `backend/app/windowing.py` and documented in `backend/README.md`.

## Feature compatibility and model limitations

The numeric feature names and order are defined in `ml/feature_extractor.py` and match the training CSV contract. The extractor decodes/resamples to mono 22,050 Hz and computes descriptor means and population variances, with the CSV's single `length` and `tempo` columns in their corresponding positions.

The original feature extraction source and exact historical Librosa environment are not available in this project. The current extraction was reconstructed and compared against the GTZAN `features_30_sec.csv` values. The project documentation reports that all 1,000 original WAV paths were attempted in the validation environment; 999 extracted successfully and `jazz.00054.wav` failed to decode. The column order matched, but numerical differences remain. For the Librosa 0.10.2.post1 validation, tempo had MAE 0.303 BPM, RMSE 4.230 BPM and maximum absolute error 83.163 BPM. These results do not establish exact feature compatibility. See `ml/README.md` and `ml/feature_validation_results_librosa_0_10_2.csv` for the recorded validation.

The saved SVM was created without probability support and does not return `predict_proba`. KNN, Decision Tree and Logistic Regression do return estimator probability values; the application explicitly describes them as uncalibrated model outputs, not confidence.

GTZAN training rows are approximately 30 seconds long. The app uses similar-duration windows for longer uploads, but the available GTZAN files do not validate genre accuracy or aggregation behavior on full-length commercial songs. No claim of validated long-track performance is made.

### Recorded held-out model evaluation

The original ML project's result files report a stratified 80/20 split with `random_state=42` on `features_30_sec.csv` (800 training rows and 200 test rows). The following metrics are reproduced from that project's `results/model_comparison.csv`; they describe those saved single-model evaluation results, not the current multi-window application's accuracy on arbitrary uploads.

| Model | Accuracy | Macro precision | Macro recall | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| KNN | 67.50% | 69.20% | 67.50% | 67.45% |
| SVM | 73.50% | 74.09% | 73.50% | 73.40% |
| Decision Tree | 63.00% | 63.18% | 63.00% | 62.81% |
| Logistic Regression | 74.00% | 75.37% | 74.00% | 74.01% |

The four classifiers' predictions may disagree. There is no majority-vote model-accuracy claim in this repository documentation.

## Database and privacy

The current app is local and single-user. There is no authentication or per-user ownership boundary. Do not expose the API publicly as configured. PostgreSQL stores analysis metadata, window offsets and counts, per-window model labels, and first-window model output/probability JSON. It does not store uploaded audio bytes or the 58 extracted features. History records can be read or deleted through the API.

The four existing tables are `analysis_history`, `analysis_windows`, `analysis_window_predictions` and `analysis_model_outputs`. The Alembic migration is under `backend/migrations/versions/`. Related window and prediction rows are configured to cascade when an analysis is deleted.

## Local setup

### 1. Python environment and backend dependencies

Use Python 3.12.x. From the project root, create an environment if one is not already present, activate it, and install dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r ml\requirements.txt
python -m pip install -r backend\requirements.txt
```

The repository's backend README documents local PostgreSQL setup. Create a local database and role, then copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL`. Do not commit `.env` or share its credentials. Apply the existing migration:

```powershell
python -m alembic -c backend\alembic.ini upgrade head
```

Start the API from the project root:

```powershell
python -m uvicorn backend.app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; Swagger UI is at `http://127.0.0.1:8000/docs`.

### 2. Frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Vite prints the development URL, usually `http://localhost:5173`. The frontend API service uses `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8000`. Copy `frontend/.env.example` to `frontend/.env` only if you need to override it.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Backend, model and database readiness |
| GET | `/api/models` | Available model names and probability support |
| GET | `/api/genres` | Genre labels from the loaded model classes |
| POST | `/api/predict` | Analyze a WAV or MP3 multipart `file` upload |
| GET | `/api/history?limit=20&offset=0` | Newest-first paginated analysis list |
| GET | `/api/history/{analysis_id}` | Saved analysis details |
| DELETE | `/api/history/{analysis_id}` | Delete a saved analysis and cascaded details |

History pagination accepts `limit` from 1 to 100 and `offset` from 0 to 1,000,000. Unknown analysis IDs return 404. API details and schemas are available through Swagger UI.

## Checks

Backend tests:

```powershell
python -B -m unittest discover -s backend\tests -v
```

Frontend TypeScript check and production build (the `build` script runs both):

```powershell
cd frontend
npm run build
```

## Known limits

- Feature extraction was reconstructed; exact numerical parity with the original CSV is not established.
- Dataset-level evaluation is on approximately 30-second GTZAN samples; it does not prove full-song accuracy.
- Multi-window agreement measures model vote agreement, not correctness probability.
- SVM does not provide probability output; other model probability outputs are not calibrated confidence.
- History is unauthenticated and intended for local, single-user use.
- Audio files and extracted feature vectors are not retained for later playback or re-analysis.
- A production deployment would require additional security, configuration, operational and long-audio validation work.

## Reference files

- `backend/README.md` - API, database and windowing behavior.
- `ml/README.md` - model input contract and feature validation details.
- `frontend/README.md` - frontend run instructions.
- `design_reference/stitch_tunescope_ai_music_classifier/` - visual design reference, not application runtime code.
