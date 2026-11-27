# FastAPI backend

## Local PostgreSQL history setup

The API stores analysis metadata and predictions only. It never stores uploaded
audio or extracted feature vectors. The initial setup is for a local, single-user
project; do not expose this unauthenticated API publicly.

1. Install/start PostgreSQL and create a local application role and database.
   Run the following as a PostgreSQL administrator (for example, in pgAdmin's
   Query Tool), replacing the example password with a local secret:

   ```sql
   CREATE ROLE music_app LOGIN PASSWORD 'replace_with_a_local_password';
   CREATE DATABASE music_genre_classification OWNER music_app;
   ```

2. Copy `backend/.env.example` to `backend/.env` and replace `CHANGE_ME` in
   `DATABASE_URL`. URL-encode reserved characters in the password if needed.
   The `.env` file is ignored by Git.

   ```powershell
   Copy-Item backend\.env.example backend\.env
   notepad backend\.env
   ```

3. Install backend dependencies and apply the versioned migration:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   .\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
   ```

4. Start the API:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
   ```

The backend verifies database readiness during startup. If the URL is absent or
the database is unavailable, the API can start for diagnostics, but health is
degraded and predictions return an error instead of claiming an analysis was
saved. Use `alembic downgrade base` only when intentionally removing the schema
and its history data.

## Start the API

From the `Music_Genre_Classification_App` project directory, install the
backend requirements into the existing project environment and run Uvicorn:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`. Interactive Swagger UI is at
`http://127.0.0.1:8000/docs`; the OpenAPI document is at
`http://127.0.0.1:8000/openapi.json`.

## Endpoints

- `GET /api/health` reports backend readiness and loaded model names.
- `GET /api/models` lists classifiers and whether each supports probabilities.
- `GET /api/genres` returns the ten labels from the saved model classes.
- `POST /api/predict` accepts a multipart `file` upload in WAV or MP3 format.
- `GET /api/history?limit=20&offset=0` lists saved analyses newest first. `limit`
  must be 1–100 and `offset` must be 0–1,000,000.
- `GET /api/history/{analysis_id}` returns the saved analysis, window predictions,
  model outputs, vote counts, and per-model stability. It returns HTTP 404 when
  the ID does not exist.
- `DELETE /api/history/{analysis_id}` deletes an analysis and its window and
  prediction rows through the existing database cascade. It returns HTTP 404
  when the ID does not exist.

History is local to this single-user application; there is no authentication or
per-user separation. PostgreSQL stores analysis metadata and predictions only,
not uploaded audio or extracted feature vectors.

Uploads default to a 20 MiB limit. Set `MAX_UPLOAD_BYTES` to change it. CORS
defaults to `http://localhost:3000` and `http://localhost:5173`; set
`CORS_ORIGINS` to a comma-separated list when the React app uses other origins.

Probability outputs are estimator outputs and are not calibrated confidence.
The saved SVM does not support `predict_proba` and returns no probability
scores.
# Multi-window prediction policy

`POST /api/predict` decodes the upload once to mono 22,050 Hz, then analyzes
in-memory waveform slices with the existing ordered 58-feature extractor and
the four unchanged saved model pipelines.

- The fixed window length is **661,794 samples** (30.013333 seconds), the
  median `length` in the GTZAN training CSV. The hop is 330,750 samples (15
  seconds), so regular windows overlap by 15 seconds.
- Only complete target-length windows are used for longer audio. A final
  window is aligned to the recording's end when the regular hop sequence does
  not already reach it; duplicate start positions are not added. Any short
  trailing remainder is otherwise omitted.
- If a whole upload is between the CSV minimum (660,000 samples) and the
  target median window length, it is analyzed once at its natural length. It
  is never padded. Shorter audio is rejected with HTTP 422.
- At most 128 windows are processed. A metadata preflight rejects audio that
  would exceed this limit before decoding the waveform.
- `windows` reports each window's sample and second offsets, actual sample
  count, end alignment, overlap with its predecessor, and all four genre
  labels. The legacy top-level `predictions` and its probability scores refer
  only to window 0 (`predictions_scope: "first_window"`). The SVM has no
  `predict_proba` output.
- Every model-window label is one vote. `final_genre` is set only when a genre
  has strictly more than half of all votes. Otherwise it is `null`; no
  alphabetical or other arbitrary tie-break is applied. `agreement_score` is
  the winning genre's percentage of all votes when consensus exists and is
  otherwise `null`. `leading_vote_share` is still reported without consensus.
  These are vote agreement measures, not calibrated confidence or probability
  of correctness. `model_stability` reports each model's per-window counts,
  a unique mode or `null` on a tie, and the percentage of its windows voting
  for that mode.

Windowing and aggregation are validated by deterministic tests and integration
checks. The existing GTZAN files are approximately 30 seconds long, so they do
not validate genre accuracy or aggregation behavior on full-length songs.
