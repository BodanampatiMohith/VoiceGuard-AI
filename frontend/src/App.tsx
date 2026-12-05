import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/layout/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Calls from './pages/Calls'
import CallDetail from './pages/CallDetail'
import Audits from './pages/Audits'
import AuditDetail from './pages/AuditDetail'
import Alerts from './pages/Alerts'
import Policies from './pages/Policies'
import AgentScorecard from './pages/AgentScorecard'
import Users from './pages/Users'
import { ToastContainer } from './components/ui/Toast'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/calls" element={<Calls />} />
          <Route path="/calls/:callId" element={<CallDetail />} />
          <Route path="/audits" element={<Audits />} />
          <Route path="/audits/:auditId" element={<AuditDetail />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/policies" element={<Policies />} />
          <Route path="/agents" element={<AgentScorecard />} />
          <Route path="/users" element={<Users />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
      <ToastContainer />
    </BrowserRouter>
  )
}
