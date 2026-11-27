# Music Genre Classification frontend

React, TypeScript, and Vite frontend for the Music Genre Classification
project. The Predict page uploads WAV or MP3 audio to the FastAPI backend and
displays the four model results.

## Requirements

- Node.js 22.12 or newer (the project was built with Node 22.20)
- npm

## Install and run

From this `frontend` directory:

```bash
npm install
npm run dev
```

Open the local URL printed by Vite, usually `http://localhost:5173`.

To create and preview a production build:

```bash
npm run build
npm run preview
```

Copy `.env.example` to `.env` to configure `VITE_API_BASE_URL`. It defaults in
the frontend service to `http://127.0.0.1:8000` when the variable is absent.
