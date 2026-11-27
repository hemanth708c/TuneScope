import type {
  GenresResponse,
  HealthResponse,
  HistoryDetailResponse,
  HistoryListResponse,
  ModelsResponse,
  PredictResponse,
} from '../types/api'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, options)
  } catch {
    throw new ApiError(
      `Could not reach the backend at ${API_BASE_URL}. Check that the API is running.`,
      0,
    )
  }

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? payload.detail
        : null
    const message =
      typeof detail === 'string'
        ? detail
        : `The backend returned an error (${response.status}). Please try again.`
    throw new ApiError(message, response.status)
  }

  return payload as T
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('/api/health')
}

export function getModels(): Promise<ModelsResponse> {
  return request<ModelsResponse>('/api/models')
}

export function getGenres(): Promise<GenresResponse> {
  return request<GenresResponse>('/api/genres')
}

export function predictGenre(audioFile: File): Promise<PredictResponse> {
  const formData = new FormData()
  formData.append('file', audioFile)

  // Do not set Content-Type here; fetch adds the multipart boundary itself.
  return request<PredictResponse>('/api/predict', {
    method: 'POST',
    body: formData,
  })
}

export function getAnalysisHistory(limit = 10, offset = 0): Promise<HistoryListResponse> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return request<HistoryListResponse>(`/api/history?${query.toString()}`)
}

export function getAnalysisHistoryDetail(analysisId: string): Promise<HistoryDetailResponse> {
  return request<HistoryDetailResponse>(`/api/history/${encodeURIComponent(analysisId)}`)
}

export function deleteAnalysisHistory(analysisId: string): Promise<void> {
  return request<void>(`/api/history/${encodeURIComponent(analysisId)}`, { method: 'DELETE' })
}
