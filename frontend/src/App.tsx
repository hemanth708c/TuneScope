import { Navigate, Route, Routes } from 'react-router'
import SiteLayout from './components/SiteLayout'
import HomePage from './pages/HomePage'
import HistoryPage from './pages/HistoryPage'
import PredictPage from './pages/PredictPage'
import AboutPage from './pages/AboutPage'

function App() {
  return (
    <SiteLayout>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/predict" element={<PredictPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/history/:analysisId" element={<HistoryPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </SiteLayout>
  )
}

export default App
