import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from '@/components/app-layout'
import ComingSoon from '@/pages/ComingSoon'
import Dashboard from '@/pages/Dashboard'
import Landing from '@/pages/Landing'
import Login from '@/pages/Login'
import Signup from '@/pages/Signup'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/login" element={<Login />} />
      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/jobs/new" element={<ComingSoon title="Post a job" milestone="A2" />} />
        <Route path="/jobs" element={<ComingSoon title="My jobs" milestone="A2" />} />
        <Route path="/applicants" element={<ComingSoon title="Applicants" milestone="A5" />} />
        <Route path="/complaints" element={<ComingSoon title="Complaints" milestone="A6" />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
