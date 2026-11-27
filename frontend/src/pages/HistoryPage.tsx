import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import PredictionResults from '../components/PredictionResults'
import {
  ApiError,
  deleteAnalysisHistory,
  getAnalysisHistory,
  getAnalysisHistoryDetail,
} from '../services/api'
import type { HistoryDetailResponse, HistoryListItem } from '../types/api'

const PAGE_SIZE = 10

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

function HistoryPage() {
  const { analysisId } = useParams<{ analysisId: string }>()
  const navigate = useNavigate()
  const location = useLocation()
  const [items, setItems] = useState<HistoryListItem[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [detail, setDetail] = useState<HistoryDetailResponse | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let active = true
    setIsLoading(true)
    setError(null)

    if (analysisId) {
      setDetail(null)
      getAnalysisHistoryDetail(analysisId)
        .then((result) => {
          if (active) setDetail(result)
        })
        .catch((cause: unknown) => {
          if (active) {
            setError(cause instanceof ApiError ? cause.message : 'Could not load this saved analysis.')
          }
        })
        .finally(() => {
          if (active) setIsLoading(false)
        })
    } else {
      setDetail(null)
      getAnalysisHistory(PAGE_SIZE, offset)
        .then((response) => {
          if (active) {
            setItems(response.items)
            setTotal(response.total)
          }
        })
        .catch((cause: unknown) => {
          if (active) {
            setError(cause instanceof ApiError ? cause.message : 'Could not load analysis history.')
          }
        })
        .finally(() => {
          if (active) setIsLoading(false)
        })
    }

    return () => {
      active = false
    }
  }, [analysisId, offset, reloadKey])

  useEffect(() => {
    const state = location.state as { notice?: string } | null
    if (state?.notice) setNotice(state.notice)
  }, [location.state])

  async function handleDelete(item: HistoryListItem) {
    const confirmed = window.confirm(`Delete the saved analysis for "${item.filename}"?`)
    if (!confirmed) return

    setError(null)
    try {
      await deleteAnalysisHistory(item.analysis_id)
      setNotice('Analysis deleted.')
      if (items.length === 1 && offset > 0) {
        setOffset(Math.max(0, offset - PAGE_SIZE))
      } else {
        setReloadKey((value) => value + 1)
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not delete this analysis.')
    }
  }

  async function handleDeleteDetail(result: HistoryDetailResponse) {
    const confirmed = window.confirm(`Delete the saved analysis for "${result.filename}"?`)
    if (!confirmed || !result.analysis_id) return

    try {
      await deleteAnalysisHistory(result.analysis_id)
      navigate('/history', { state: { notice: 'Analysis deleted.' } })
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not delete this analysis.')
    }
  }

  if (analysisId) {
    return (
      <div className="page-wrap history-page">
        <div className="history-heading">
          <Link className="history-back-link" to="/history">&larr; All analyses</Link>
          <p className="eyebrow"><span className="eyebrow-line" /> SAVED ANALYSIS</p>
          <h1>Analysis details</h1>
          <p>Review the saved track-level result and its window-by-window model outputs.</p>
        </div>

        {isLoading && <p className="history-state" role="status">Loading saved analysis...</p>}
        {error && <div className="api-error history-message" role="alert"><strong>Could not open this analysis.</strong><p>{error}</p></div>}
        {detail && (
          <>
            <div className="history-detail-actions">
              <span>{formatDate(detail.created_at)}</span>
              <button className="history-delete-button" type="button" onClick={() => void handleDeleteDetail(detail)}>
                Delete analysis
              </button>
            </div>
            <PredictionResults result={detail} onStartOver={() => navigate('/predict')} />
          </>
        )}
      </div>
    )
  }

  const firstItem = total === 0 ? 0 : offset + 1
  const lastItem = Math.min(offset + items.length, total)

  return (
    <div className="page-wrap history-page">
      <div className="history-heading">
        <p className="eyebrow"><span className="eyebrow-line" /> YOUR LISTENING ARCHIVE</p>
        <h1>Analysis history</h1>
        <p>Return to previous track analyses and their detailed model results.</p>
      </div>

      {notice && <p className="history-notice" role="status">{notice}</p>}
      {error && (
        <div className="api-error history-message" role="alert">
          <div><strong>History is unavailable.</strong><p>{error}</p></div>
          <button className="history-retry-button" type="button" onClick={() => setReloadKey((value) => value + 1)}>Try again</button>
        </div>
      )}
      {isLoading && <p className="history-state" role="status">Loading your analyses...</p>}

      {!isLoading && !error && items.length === 0 && (
        <section className="history-empty">
          <span className="history-empty-icon" aria-hidden="true">Music</span>
          <h2>No saved analyses yet</h2>
          <p>Your completed track analyses will appear here.</p>
          <Link className="button button-primary" to="/predict">Analyze a track <span aria-hidden="true">&rarr;</span></Link>
        </section>
      )}

      {!isLoading && !error && items.length > 0 && (
        <>
          <div className="history-list" aria-label="Saved analyses">
            {items.map((item) => (
              <article className="history-row" key={item.analysis_id}>
                <Link className="history-row-main" to={`/history/${item.analysis_id}`}>
                  <span className="history-row-file">{item.filename}</span>
                  <span className="history-row-date">{formatDate(item.created_at)}</span>
                  <span className={`history-genre-pill${item.consensus ? '' : ' is-no-consensus'}`}>
                    {item.consensus ? item.final_genre : 'No consensus'}
                  </span>
                  <span className="history-row-agreement">
                    {item.agreement_score === null ? 'No agreement score' : `${item.agreement_score.toFixed(1)}% agreement`}
                  </span>
                  <span className="history-row-windows">
                    {item.windows_analyzed} {item.windows_analyzed === 1 ? 'window' : 'windows'}
                  </span>
                  <span className="history-row-open" aria-hidden="true">&rarr;</span>
                </Link>
                <button
                  className="history-delete-button"
                  type="button"
                  onClick={() => void handleDelete(item)}
                  aria-label={`Delete analysis for ${item.filename}`}
                >
                  Delete
                </button>
              </article>
            ))}
          </div>

          <div className="history-pagination" aria-label="History pagination">
            <span>{firstItem}-{lastItem} of {total}</span>
            <div>
              <button type="button" onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} disabled={offset === 0}>
                Previous
              </button>
              <button type="button" onClick={() => setOffset(offset + PAGE_SIZE)} disabled={offset + PAGE_SIZE >= total}>
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default HistoryPage
