import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from '@/components/app-layout'
import { DevMode } from '@/components/dev-mode'
import AdminEmployers from '@/pages/AdminEmployers'
import AdminFeed from '@/pages/AdminFeed'
import AdminFraud from '@/pages/AdminFraud'
import AdminMetrics from '@/pages/AdminMetrics'
import AdminWorkers from '@/pages/AdminWorkers'
import AdminComplaints from '@/pages/AdminComplaints'
import Applicants from '@/pages/Applicants'
import AdminReview from '@/pages/AdminReview'
import JobDetail from '@/pages/JobDetail'
import MyJobs from '@/pages/MyJobs'
import PostJob from '@/pages/PostJob'
import Complaints from '@/pages/Complaints'
import Dashboard from '@/pages/Dashboard'
import Landing from '@/pages/Landing'

export default function App() {
  return (
    <>
    <Routes>
      <Route path="/" element={<Landing />} />
      {/* Login and register are popups over the landing page */}
      <Route path="/signup" element={<Landing />} />
      <Route path="/register" element={<Landing />} />
      <Route path="/login" element={<Landing />} />
      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/jobs/new" element={<PostJob />} />
        <Route path="/jobs" element={<MyJobs />} />
        <Route path="/jobs/:id" element={<JobDetail />} />
        <Route path="/admin" element={<AdminReview />} />
        <Route path="/applicants" element={<Applicants />} />
        <Route path="/complaints" element={<Complaints />} />
        <Route path="/admin/complaints" element={<AdminComplaints />} />
        <Route path="/admin/metrics" element={<AdminMetrics />} />
        <Route path="/admin/feed" element={<AdminFeed />} />
        <Route path="/admin/employers" element={<AdminEmployers />} />
        <Route path="/admin/workers" element={<AdminWorkers />} />
        <Route path="/admin/fraud" element={<AdminFraud />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    <DevMode />
    </>
  )
}
