import { lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from '@/components/app-layout'
import { DevMode } from '@/components/dev-mode'
import { SlowServerNotice, TopProgress } from '@/components/loading'
import Dashboard from '@/pages/Dashboard'
import Landing from '@/pages/Landing'

// Pages after the dashboard load when first opened, so the first visit downloads less.
const AdminEmployers = lazy(() => import('@/pages/AdminEmployers'))
const AdminFeed = lazy(() => import('@/pages/AdminFeed'))
const AdminFraud = lazy(() => import('@/pages/AdminFraud'))
const AdminMetrics = lazy(() => import('@/pages/AdminMetrics'))
const AdminWorkers = lazy(() => import('@/pages/AdminWorkers'))
const AdminComplaints = lazy(() => import('@/pages/AdminComplaints'))
const Applicants = lazy(() => import('@/pages/Applicants'))
const AdminReview = lazy(() => import('@/pages/AdminReview'))
const JobDetail = lazy(() => import('@/pages/JobDetail'))
const MyJobs = lazy(() => import('@/pages/MyJobs'))
const PostJob = lazy(() => import('@/pages/PostJob'))
const Complaints = lazy(() => import('@/pages/Complaints'))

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
    <TopProgress />
    <SlowServerNotice />
    </>
  )
}
