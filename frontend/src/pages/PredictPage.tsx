import { useState } from 'react'
import AudioUpload from '../components/AudioUpload'
import PredictionResults from '../components/PredictionResults'
import { ApiError, predictGenre } from '../services/api'
import type { PredictResponse } from '../types/api'

function PredictPage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [result, setResult] = useState<PredictResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  function handleFileChange(file: File | null) {
    setSelectedFile(file)
    setResult(null)
    setError(null)
  }

  async function handlePredict() {
    if (!selectedFile || isLoading) return

    setIsLoading(true)
    setError(null)
    setResult(null)

    try {
      const prediction = await predictGenre(selectedFile)
      setResult(prediction)
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : 'Something went wrong while predicting the genre. Please try again.',
      )
    } finally {
      setIsLoading(false)
    }
  }

  function startAnotherTrack() {
    setSelectedFile(null)
    setResult(null)
    setError(null)
  }

  return (
    <div className="page-wrap predict-page predict-page-integrated">
      <div className="predict-heading">
        <p className="eyebrow"><span className="eyebrow-line" /> AUDIO CLASSIFICATION</p>
        <h1>Analyze your music</h1>
        <p className="predict-intro">
          Upload a track to extract audio features and compare four trained genre classifiers. WAV and MP3 files are supported.
        </p>
      </div>

      <AudioUpload
        selectedFile={selectedFile}
        isLoading={isLoading}
        onFileChange={handleFileChange}
        onPredict={handlePredict}
      />

      {error && (
        <div className="api-error" role="alert">
          <span className="api-error-icon" aria-hidden="true">!</span>
          <div>
            <strong>We couldn&apos;t analyze that track.</strong>
            <p>{error}</p>
          </div>
        </div>
      )}

      {isLoading && (
        <div className="analysis-status" role="status" aria-live="polite">
          <span className="loading-spinner loading-spinner-dark" />
          <span>Analyzing audio windows and comparing models...</span>
        </div>
      )}

      {result && (
        <PredictionResults result={result} onStartOver={startAnotherTrack} />
      )}

      {!result && !error && !isLoading && (
        <p className="upload-footnote">Your file is used only for this prediction request.</p>
      )}
    </div>
  )
}

export default PredictPage
