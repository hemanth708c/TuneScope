export type ModelKey =
  | 'knn'
  | 'svm'
  | 'decision_tree'
  | 'logistic_regression'

export interface HealthResponse {
  status: string
  backend_ready: boolean
  database_ready: boolean
  all_models_loaded: boolean
  loaded_models: string[]
  expected_models: string[]
}

export interface ModelInfo {
  name: string
  probabilities_supported: boolean
  probability_note: string
}

export interface ModelsResponse {
  models: ModelInfo[]
}

export interface GenresResponse {
  genres: string[]
}

export interface ModelPrediction {
  predicted_genre: string
  probabilities_supported: boolean
  class_probabilities: Record<string, number> | null
  probability_note: string
}

export interface UploadedFile {
  filename: string
  size_bytes: number
  content_type: string | null
}

export interface WindowPrediction {
  window_index: number
  start_sample: number
  end_sample: number
  sample_count: number
  start_seconds: number
  end_seconds: number
  end_aligned: boolean
  overlap_with_previous_samples: number
  overlap_with_previous_seconds: number
  overlaps_previous: boolean
  predictions: Record<ModelKey, string>
}

export interface ModelStability {
  windows_analyzed: number
  genre_vote_counts: Record<string, number>
  most_frequent_genre: string | null
  agreement_percent: number | null
  mode_tied: boolean
}

export interface PredictResponse {
  analysis_id: string | null
  filename: string
  uploaded_file: UploadedFile
  features_extracted: number
  predictions: Record<ModelKey, ModelPrediction>
  predictions_scope: string
  window_duration_seconds: number
  hop_duration_seconds: number
  windows_analyzed: number
  windows: WindowPrediction[]
  consensus: boolean
  vote_counts: Record<string, number>
  total_votes: number
  final_genre: string | null
  agreement_score: number | null
  leading_vote_share: number | null
  model_stability: Record<ModelKey, ModelStability>
  agreement_label: string
  agreement_disclaimer: string
  probability_disclaimer: string
}

export interface HistoryListItem {
  analysis_id: string
  filename: string
  created_at: string
  consensus: boolean
  final_genre: string | null
  agreement_score: number | null
  leading_vote_share: number | null
  windows_analyzed: number
  total_votes: number
}

export interface HistoryListResponse {
  items: HistoryListItem[]
  total: number
  limit: number
  offset: number
}

export interface HistoryDetailResponse extends PredictResponse {
  created_at: string
}
