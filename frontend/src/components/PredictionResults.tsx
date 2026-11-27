import type { ModelKey, ModelPrediction, PredictResponse } from '../types/api'

const MODEL_CARDS: { key: ModelKey; name: string }[] = [
  { key: 'knn', name: 'KNN' },
  { key: 'svm', name: 'SVM' },
  { key: 'decision_tree', name: 'Decision Tree' },
  { key: 'logistic_regression', name: 'Logistic Regression' },
]

interface PredictionResultsProps {
  result: PredictResponse
  onStartOver: () => void
}

function formatTime(seconds: number): string {
  const totalTenths = Math.round(seconds * 10)
  const minutes = Math.floor(totalTenths / 600)
  const remainder = (totalTenths % 600) / 10
  return `${minutes}:${remainder.toFixed(1).padStart(4, '0')}`
}

function PredictionResults({ result, onStartOver }: PredictionResultsProps) {
  const selectedVotes = result.final_genre
    ? result.vote_counts[result.final_genre] ?? 0
    : 0
  const leadingGenres = Object.entries(result.vote_counts)
    .filter(([, votes]) => votes > 0)
    .sort((left, right) => right[1] - left[1])
  const highestVoteCount = Math.max(1, ...leadingGenres.map(([, votes]) => votes))

  return (
    <section className="results-section" aria-labelledby="results-title" aria-live="polite">
      <div className="results-heading">
        <div>
          <p className="eyebrow eyebrow-small">STEP 02 / TRACK ANALYSIS</p>
          <h2 id="results-title">Your listening report</h2>
          <p className="results-filename">Analysis for <strong>{result.filename}</strong></p>
        </div>
        <button className="text-button" type="button" onClick={onStartOver}>
          Analyze another track <span aria-hidden="true">↗</span>
        </button>
      </div>

      <section
        className={`track-result${result.consensus ? ' has-consensus' : ' no-consensus'}`}
        aria-label={result.consensus ? 'Track-level result' : 'No consensus result'}
      >
        <div className="track-result-main">
          <p className="track-result-kicker">
            {result.consensus ? 'TRACK-LEVEL GENRE' : 'MODEL AGREEMENT'}
          </p>
          <h3>{result.consensus ? result.final_genre : 'No clear consensus'}</h3>
          <p className="track-result-explanation">
            {result.consensus
              ? `${selectedVotes} of ${result.total_votes} model-window votes selected ${result.final_genre}.`
              : `The models disagreed across ${result.windows_analyzed} analyzed ${result.windows_analyzed === 1 ? 'window' : 'windows'}, so no genre is recommended.`}
          </p>
        </div>
        <div className="track-result-metrics">
          {result.consensus ? (
            <div className="track-result-agreement">
              <span className="track-result-metric-label">{result.agreement_label}</span>
              <strong>{result.agreement_score === null ? '—' : `${result.agreement_score.toFixed(1)}%`}</strong>
            </div>
          ) : (
            <div className="track-result-agreement">
              <span className="track-result-metric-label">Leading vote share</span>
              <strong>{result.leading_vote_share === null ? '—' : `${result.leading_vote_share.toFixed(1)}%`}</strong>
            </div>
          )}
          <div className="track-result-window-count">
            <strong>{result.windows_analyzed}</strong>
            <span>{result.windows_analyzed === 1 ? 'window analyzed' : 'windows analyzed'}</span>
          </div>
        </div>
      </section>
      <p className="agreement-disclaimer">{result.agreement_disclaimer}</p>

      <details className="analysis-details">
        <summary>View detailed analysis</summary>
        <div className="analysis-details-content">
          <section className="analysis-subsection" aria-labelledby="genre-votes-title">
            <div className="analysis-section-heading">
              <div>
                <p className="eyebrow eyebrow-small">01 / AGGREGATE</p>
                <h3 id="genre-votes-title">Overall genre voting</h3>
              </div>
              <span className="analysis-total-votes">{result.total_votes} total votes</span>
            </div>
            {leadingGenres.length > 0 ? (
              <div className="genre-vote-list">
                {leadingGenres.map(([genre, votes]) => (
                  <div className="genre-vote-row" key={genre}>
                    <span className="genre-vote-name">{genre}</span>
                    <span
                      className="genre-vote-track"
                      role="img"
                      aria-label={`${genre}: ${votes} of ${result.total_votes} votes`}
                    >
                      <span style={{ width: `${(votes / highestVoteCount) * 100}%` }} />
                    </span>
                    <span className="genre-vote-count">{votes}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="analysis-empty">No genre votes were returned.</p>
            )}
            <p className="leading-share-note">
              Leading vote share: {result.leading_vote_share === null ? 'unavailable' : `${result.leading_vote_share.toFixed(1)}%`}
              {' '}of {result.total_votes} model-window votes.
            </p>
          </section>

          <section className="analysis-subsection" aria-labelledby="model-stability-title">
            <div className="analysis-section-heading">
              <div>
                <p className="eyebrow eyebrow-small">02 / MODEL VIEW</p>
                <h3 id="model-stability-title">Model stability</h3>
              </div>
              <span className="analysis-total-votes">Across each model&apos;s windows</span>
            </div>
            <div className="stability-list">
              {MODEL_CARDS.map(({ key, name }) => {
                const stability = result.model_stability[key]
                if (!stability) return null
                return (
                  <div className="stability-row" key={key}>
                    <span className="stability-model">{name}</span>
                    <span className="stability-genre">
                      {stability.most_frequent_genre ?? 'No stable genre'}
                      {stability.mode_tied && <span className="stability-tie">Tied</span>}
                    </span>
                    <span className="stability-percent">
                      {stability.agreement_percent === null
                        ? '—'
                        : `${stability.agreement_percent.toFixed(1)}% stability`}
                    </span>
                    <span className="stability-windows">
                      {stability.windows_analyzed} {stability.windows_analyzed === 1 ? 'window' : 'windows'}
                    </span>
                  </div>
                )
              })}
            </div>
            <p className="analysis-footnote">Model stability is the share of that model&apos;s windows voting for its most frequent genre.</p>
          </section>

          <section className="analysis-subsection" aria-labelledby="window-predictions-title">
            <div className="analysis-section-heading">
              <div>
                <p className="eyebrow eyebrow-small">03 / SEGMENTS</p>
                <h3 id="window-predictions-title">Window-by-window predictions</h3>
              </div>
              <span className="analysis-total-votes">
                {result.window_duration_seconds.toFixed(2)}s windows · {result.hop_duration_seconds.toFixed(0)}s hop
              </span>
            </div>
            <div className="window-list">
              {result.windows.map((window) => (
                <details className="window-card" key={window.window_index}>
                  <summary>
                    <span className="window-card-title">Window {window.window_index}</span>
                    <span className="window-card-time">
                      {formatTime(window.start_seconds)}–{formatTime(window.end_seconds)}
                    </span>
                    <span className="window-card-samples">{window.sample_count.toLocaleString()} samples</span>
                  </summary>
                  <div className="window-card-content">
                    <div className="window-flags">
                      <span>{window.end_aligned ? 'End-aligned window' : 'Regular window'}</span>
                      <span>{window.overlaps_previous ? `Overlaps previous by ${window.overlap_with_previous_seconds.toFixed(2)}s` : 'No overlap with previous window'}</span>
                    </div>
                    <dl className="window-predictions">
                      {MODEL_CARDS.map(({ key, name }) => (
                        <div key={key}>
                          <dt>{name}</dt>
                          <dd>{window.predictions[key]}</dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                </details>
              ))}
            </div>
          </section>

          <details className="first-window-details">
            <summary>First-window model outputs</summary>
            <p className="analysis-footnote">
              These are the estimator outputs for the first window only. They are not the track-level result; probability outputs are not calibrated confidence scores.
            </p>
            <div className="first-window-list">
              {MODEL_CARDS.map(({ key, name }) => {
                const prediction: ModelPrediction | undefined = result.predictions[key]
                if (!prediction) return null
                const probabilities = prediction.class_probabilities
                  ? Object.entries(prediction.class_probabilities).sort((a, b) => b[1] - a[1])
                  : []
                return (
                  <section className="first-window-model" key={key}>
                    <div className="first-window-model-heading">
                      <strong>{name}</strong>
                      <span>{prediction.predicted_genre}</span>
                    </div>
                    {probabilities.length > 0 ? (
                      <ul className="first-window-probabilities">
                        {probabilities.map(([genre, value]) => (
                          <li key={genre}>
                            <span>{genre}</span>
                            <span>{(value * 100).toFixed(1)}%</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="svm-note-text">{prediction.probability_note}</p>
                    )}
                  </section>
                )
              })}
            </div>
          </details>
          <p className="probability-disclaimer">{result.probability_disclaimer}</p>
        </div>
      </details>
    </section>
  )
}

export default PredictionResults
