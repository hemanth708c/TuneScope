import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { ApiError, getGenres } from '../services/api'

function HomePage() {
  const [genres, setGenres] = useState<string[]>([])
  const [genreError, setGenreError] = useState<string | null>(null)
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(true)
  const [videoUnavailable, setVideoUnavailable] = useState(false)
  const videoRef = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)')
    const updatePreference = () => setPrefersReducedMotion(motionPreference.matches)
    updatePreference()
    motionPreference.addEventListener('change', updatePreference)
    return () => motionPreference.removeEventListener('change', updatePreference)
  }, [])

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    if (prefersReducedMotion) {
      video.pause()
      return
    }

    void video.play().catch(() => setVideoUnavailable(true))
  }, [prefersReducedMotion])

  useEffect(() => {
    let active = true
    getGenres()
      .then((response) => {
        if (active) setGenres(response.genres)
      })
      .catch((cause: unknown) => {
        if (active) {
          setGenreError(cause instanceof ApiError ? cause.message : 'Could not load the supported genres.')
        }
      })
    return () => { active = false }
  }, [])

  return (
    <div className="page-wrap home-page">
      <section className="home-hero" aria-labelledby="home-title">
        <div className="home-hero-copy">
          <p className="eyebrow"><span className="eyebrow-line" /> GTZAN / MUSIC GENRE CLASSIFICATION</p>
          <h1 id="home-title">Discover the genre<br />behind <span>every sound.</span></h1>
          <p className="home-hero-description">
            Explore how four classic machine learning models interpret a track through its audio features.
          </p>
          <div className="home-hero-actions">
            <Link className="button button-primary" to="/predict">Analyze a track <span aria-hidden="true">&rarr;</span></Link>
            <a className="home-secondary-link" href="#how-it-works">How it works <span aria-hidden="true">&darr;</span></a>
          </div>
          <p className="home-hero-caption"><span /> Audio features, model predictions, and track-level agreement</p>
        </div>

        <div className="sound-panel" aria-label="Illustration of an audio waveform and project specifications">
          <div className="sound-panel-topline">
            <span>TUNESCOPE / ANALYSIS</span>
            <span className="sound-panel-status"><i /> MODEL STUDY</span>
          </div>
          {videoUnavailable ? (
            <div className="sound-video-fallback" role="img" aria-label="Video preview unavailable">
              <span>VIDEO PREVIEW UNAVAILABLE</span>
            </div>
          ) : (
            <video
              ref={videoRef}
              className="sound-panel-video"
              autoPlay={!prefersReducedMotion}
              loop
              muted
              playsInline
              controls={false}
              preload="metadata"
              aria-hidden="true"
              onError={() => setVideoUnavailable(true)}
            >
              <source src="/videos/tunescope-wave.mp4" type="video/mp4" />
            </video>
          )}
          <div className="sound-panel-specs">
            <div><strong>58</strong><span>audio features</span></div>
            <span className="sound-panel-separator" />
            <div><strong>04</strong><span>trained models</span></div>
            <span className="sound-panel-separator" />
            <div><strong>10</strong><span>genre classes</span></div>
          </div>
        </div>
      </section>

      <section className="home-process" id="how-it-works" aria-labelledby="process-title">
        <div className="home-section-intro">
          <p className="eyebrow eyebrow-small">THE PROCESS</p>
          <h2 id="process-title">Sound, made easier to explore.</h2>
        </div>
        <article className="process-step">
          <span className="process-index">01</span>
          <span className="process-glyph process-glyph-upload" aria-hidden="true"><i /></span>
          <h3>Upload audio</h3>
          <p>Choose a WAV or MP3 track to analyze.</p>
        </article>
        <article className="process-step">
          <span className="process-index">02</span>
          <span className="process-glyph process-glyph-wave" aria-hidden="true"><i /><i /><i /><i /><i /></span>
          <h3>Extract features</h3>
          <p>Librosa describes timbre, rhythm, and other audio characteristics.</p>
        </article>
        <article className="process-step">
          <span className="process-index">03</span>
          <span className="process-glyph process-glyph-compare" aria-hidden="true"><i /><i /><i /><i /></span>
          <h3>Compare models</h3>
          <p>Review each model and how their window predictions agree.</p>
        </article>
      </section>

      <section className="home-genres" aria-labelledby="genres-title">
        <div>
          <p className="eyebrow eyebrow-small">THE LABEL SET</p>
          <h2 id="genres-title">Supported genres</h2>
        </div>
        {genreError ? (
          <p className="home-genre-state" role="status">Genre list unavailable. You can still analyze a track.</p>
        ) : genres.length > 0 ? (
          <div className="home-genre-tags" aria-live="polite">
            {genres.map((genre) => <span key={genre}>{genre}</span>)}
          </div>
        ) : (
          <p className="home-genre-state" role="status">Loading supported genres...</p>
        )}
        <Link className="home-about-link" to="/about">About the project <span aria-hidden="true">&rarr;</span></Link>
      </section>
    </div>
  )
}

export default HomePage
