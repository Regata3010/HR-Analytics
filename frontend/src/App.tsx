import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import PipelineHub from './pages/PipelineHub'
import Dashboard from './pages/Dashboard'
import Predictions from './pages/Predictions'
import Copilot from './pages/Copilot'
import NetworkGraph from './pages/NetworkGraph'
import FairnessAudit from './pages/FairnessAudit'
import ManagerLeaderboard from './pages/ManagerLeaderboard'
import DriftDetector from './pages/DriftDetector'
import OutcomeCorrelation from './pages/OutcomeCorrelation'
import RoiCalculator from './pages/RoiCalculator'
import PulseBot from './pages/PulseBot'
import HrisConnector from './pages/HrisConnector'
import PowerBIExport from './pages/PowerBIExport'

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/pipeline" replace />} />
        <Route path="/pipeline" element={<PipelineHub />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/predictions" element={<Predictions />} />
        <Route path="/copilot" element={<Copilot />} />
        <Route path="/network" element={<NetworkGraph />} />
        <Route path="/fairness" element={<FairnessAudit />} />
        <Route path="/managers" element={<ManagerLeaderboard />} />
        <Route path="/drift" element={<DriftDetector />} />
        <Route path="/outcomes" element={<OutcomeCorrelation />} />
        <Route path="/roi" element={<RoiCalculator />} />
        <Route path="/pulse" element={<PulseBot />} />
        <Route path="/integrations" element={<HrisConnector />} />
        <Route path="/export" element={<PowerBIExport />} />
      </Routes>
    </Layout>
  )
}
