import { Link } from 'react-router'

const models = [
  { number: '01', name: 'K-Nearest Neighbors', short: 'KNN', copy: 'Compares a feature vector with nearby examples from the training data.' },
  { number: '02', name: 'Support Vector Machine', short: 'SVM', copy: 'Uses a learned decision boundary to separate genre classes.' },
  { number: '03', name: 'Decision Tree', short: 'Decision Tree', copy: 'Applies learned feature splits to reach a genre label.' },
  { number: '04', name: 'Logistic Regression', short: 'Logistic Regression', copy: 'Uses a linear classification model to estimate class scores.' },
]

function AboutPage() {
  return (
    <div className="page-wrap about-page">
      <header className="about-heading">
        <p className="eyebrow"><span className="eyebrow-line" /> PROJECT NOTES</p>
        <h1>About TuneScope</h1>
        <p>
          A music genre classification project that turns audio into measurable features and compares four saved classifiers.
        </p>
      </header>

      <section className="about-overview" aria-label="Project overview">
        <div className="about-overview-copy">
          <p className="eyebrow eyebrow-small">THE DATA</p>
          <h2>Built around GTZAN</h2>
          <p>
            The classifiers were trained with GTZAN audio features. The application supports ten genre labels and extracts 58 ordered audio features for prediction.
          </p>
        </div>
        <dl className="about-facts">
          <div><dt>Dataset</dt><dd>GTZAN</dd></div>
          <div><dt>Genre classes</dt><dd>10</dd></div>
          <div><dt>Audio features</dt><dd>58</dd></div>
          <div><dt>Feature library</dt><dd>Librosa</dd></div>
        </dl>
      </section>

      <section className="about-section" aria-labelledby="about-models-title">
        <div className="about-section-heading">
          <div><p className="eyebrow eyebrow-small">FOUR CLASSIFIERS</p><h2 id="about-models-title">Machine learning models</h2></div>
          <p>Each model evaluates the same extracted feature representation.</p>
        </div>
        <div className="about-model-grid">
          {models.map((model) => (
            <article className="about-model-card" key={model.short}>
              <span className="about-model-index">{model.number}</span>
              <h3>{model.name}</h3>
              <p>{model.copy}</p>
            </article>
          ))}
        </div>
        <p className="about-note">The saved SVM does not provide <code>predict_proba</code>. Other estimator probability outputs are not calibrated confidence scores.</p>
      </section>

      <section className="about-two-column">
        <article className="about-info-card">
          <p className="eyebrow eyebrow-small">AUDIO FEATURES</p>
          <h2>From waveform to descriptors</h2>
          <p>
            Librosa extracts the project&apos;s 58 time, spectral, and rhythm features from uploaded audio. The extraction implementation was reconstructed against the training CSV, and small numerical differences were observed during validation.
          </p>
          <p>Track-level agreement is the share of model-window votes supporting the selected genre. It is not a probability that the genre is correct.</p>
        </article>
        <article className="about-info-card about-stack-card">
          <p className="eyebrow eyebrow-small">APPLICATION STACK</p>
          <h2>Tools in this project</h2>
          <ul className="about-stack-list">
            <li><span>Frontend</span><strong>React + TypeScript</strong></li>
            <li><span>API</span><strong>FastAPI</strong></li>
            <li><span>Audio analysis</span><strong>Librosa</strong></li>
            <li><span>Classifiers</span><strong>Scikit-learn</strong></li>
            <li><span>History storage</span><strong>PostgreSQL</strong></li>
          </ul>
        </article>
      </section>

      <div className="about-cta">
        <p>Ready to explore a track?</p>
        <Link className="button button-primary" to="/predict">Analyze audio <span aria-hidden="true">&rarr;</span></Link>
      </div>
    </div>
  )
}

export default AboutPage
