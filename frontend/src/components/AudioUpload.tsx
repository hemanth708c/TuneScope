import { useRef, useState } from 'react'
import type { ChangeEvent, DragEvent } from 'react'

const MAX_FILE_BYTES = 20 * 1024 * 1024
const ACCEPTED_MIME_TYPES = new Set([
  'audio/wav',
  'audio/x-wav',
  'audio/wave',
  'audio/vnd.wave',
  'audio/mpeg',
  'audio/mp3',
  'audio/x-mpeg',
  'audio/x-mp3',
])

interface AudioUploadProps {
  selectedFile: File | null
  isLoading: boolean
  onFileChange: (file: File | null) => void
  onPredict: () => void
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function AudioUpload({
  selectedFile,
  isLoading,
  onFileChange,
  onPredict,
}: AudioUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [validationError, setValidationError] = useState<string | null>(null)
  const [isDragging, setIsDragging] = useState(false)

  function selectFile(file: File | null) {
    setValidationError(null)

    if (!file) return
    if (file.size === 0) {
      onFileChange(null)
      setValidationError('That file is empty. Choose an audio file with sound.')
      return
    }
    if (file.size > MAX_FILE_BYTES) {
      onFileChange(null)
      setValidationError('The file is larger than the 20 MiB upload limit.')
      return
    }

    const extension = file.name.split('.').pop()?.toLowerCase()
    if (extension !== 'wav' && extension !== 'mp3') {
      onFileChange(null)
      setValidationError('Choose an audio file in WAV or MP3 format.')
      return
    }
    if (
      file.type.toLowerCase().startsWith('audio/') &&
      !ACCEPTED_MIME_TYPES.has(file.type.toLowerCase())
    ) {
      onFileChange(null)
      setValidationError('The selected file type does not match WAV or MP3 audio.')
      return
    }

    onFileChange(file)
  }

  function handleFileSelection(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0] ?? null
    event.currentTarget.value = ''
    selectFile(file)
  }

  function handleDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setIsDragging(false)
    selectFile(event.dataTransfer.files[0] ?? null)
  }

  function removeFile() {
    onFileChange(null)
    setValidationError(null)
  }

  return (
    <section className="upload-card" aria-labelledby="upload-title">
      <div className="upload-card-heading">
        <div>
          <p className="eyebrow eyebrow-small">STEP 01 / AUDIO</p>
          <h2 id="upload-title">Choose a track</h2>
        </div>
        <span className="format-note">WAV / MP3 <i /> MAX 20 MiB</span>
      </div>

      {selectedFile ? (
        <div className="selected-file" aria-live="polite">
          <div className="file-type-icon" aria-hidden="true"><i /><i /><i /><i /><i /></div>
          <div className="selected-file-details">
            <span className="selected-file-name" title={selectedFile.name}>{selectedFile.name}</span>
            <span className="selected-file-size">{formatFileSize(selectedFile.size)} / Ready to analyze</span>
          </div>
          <label className="change-file-button">
            Change file
            <input
              ref={inputRef}
              className="visually-hidden"
              type="file"
              accept=".wav,.mp3,audio/wav,audio/mpeg"
              onChange={handleFileSelection}
              disabled={isLoading}
              aria-label="Change audio file"
            />
          </label>
          <button className="remove-file-button" type="button" onClick={removeFile} disabled={isLoading} aria-label="Remove selected file">
            Remove
          </button>
        </div>
      ) : (
        <label
          className={`dropzone${isDragging ? ' is-dragging' : ''}`}
          onDragOver={(event) => {
            event.preventDefault()
            setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            className="visually-hidden"
            type="file"
            accept=".wav,.mp3,audio/wav,audio/mpeg"
            onChange={handleFileSelection}
            disabled={isLoading}
          />
          <span className="upload-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5M5 15.5v3A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5v-3" />
            </svg>
          </span>
          <span className="dropzone-title">Drop your audio here</span>
          <span className="dropzone-subtitle">or <strong>browse files</strong> from your device</span>
          <span className="dropzone-formats">WAV and MP3 files / up to 20 MiB</span>
        </label>
      )}

      {validationError && (
        <p className="inline-error" role="alert">{validationError}</p>
      )}

      <div className="upload-actions">
        <p>Your audio is analyzed for its musical characteristics.</p>
        <button
          className="button button-primary predict-button"
          type="button"
          onClick={onPredict}
          disabled={!selectedFile || isLoading}
        >
          {isLoading ? <><span className="loading-spinner" /> Analyzing track</> : <>Analyze track <span aria-hidden="true">&rarr;</span></>}
        </button>
      </div>
    </section>
  )
}

export default AudioUpload
