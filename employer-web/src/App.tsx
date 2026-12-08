import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from '@/components/app-layout'
import AdminComplaints from '@/pages/AdminComplaints'
import Applicants from '@/pages/Applicants'
import AdminReview from '@/pages/AdminReview'
import JobDetail from '@/pages/JobDetail'
import MyJobs from '@/pages/MyJobs'
import PostJob from '@/pages/PostJob'
import Complaints from '@/pages/Complaints'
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
        <Route path="/jobs/new" element={<PostJob />} />
        <Route path="/jobs" element={<MyJobs />} />
        <Route path="/jobs/:id" element={<JobDetail />} />
        <Route path="/admin" element={<AdminReview />} />
        <Route path="/applicants" element={<Applicants />} />
        <Route path="/complaints" element={<Complaints />} />
        <Route path="/admin/complaints" element={<AdminComplaints />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
