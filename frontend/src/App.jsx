import { Route, Routes } from 'react-router-dom'
import PublicLayout from './components/layout/PublicLayout'
import DashboardLayout from './components/layout/DashboardLayout'
import ProtectedRoute from './components/routing/ProtectedRoute'
import Landing from './pages/Landing'
import NotFound from './pages/NotFound'
import Register from './pages/auth/Register'
import VerifyEmail from './pages/auth/VerifyEmail'
import Login from './pages/auth/Login'
import ForgotPassword from './pages/auth/ForgotPassword'
import ResetPassword from './pages/auth/ResetPassword'
import Invitation from './pages/auth/Invitation'
import AdminDashboard from './pages/admin/AdminDashboard'
import Schools from './pages/admin/Schools'
import CounsellorDashboard from './pages/counsellor/CounsellorDashboard'
import Questionnaire from './pages/student/Questionnaire'
import Profile from './pages/student/Profile'
import StudentDashboard from './pages/student/StudentDashboard'
import Careers from './pages/student/Careers'
import CareerDetail from './pages/student/CareerDetail'
import Recommendations from './pages/student/Recommendations'
import SkillGap from './pages/student/SkillGap'
import Roadmaps from './pages/student/Roadmaps'
import SchoolConsent from './pages/student/SchoolConsent'

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<Landing />} />
        <Route path="register" element={<Register />} />
        <Route path="verify-email" element={<VerifyEmail />} />
        <Route path="login" element={<Login />} />
        <Route path="forgot-password" element={<ForgotPassword />} />
        <Route path="reset-password" element={<ResetPassword />} />
        <Route path="invitations/:code" element={<Invitation />} />
        <Route path="*" element={<NotFound />} />
      </Route>

      <Route element={<ProtectedRoute roles={['student']} />}>
        <Route element={<DashboardLayout />}>
          <Route path="/student/dashboard" element={<StudentDashboard />} />
          <Route path="/student/questionnaire" element={<Questionnaire />} />
          <Route path="/student/profile" element={<Profile />} />
          <Route path="/student/careers" element={<Careers />} />
          <Route path="/student/careers/:slug" element={<CareerDetail />} />
          <Route path="/student/recommendations" element={<Recommendations />} />
          <Route path="/student/skill-gap" element={<SkillGap />} />
          <Route path="/student/roadmaps" element={<Roadmaps />} />
          <Route path="/student/school-consent" element={<SchoolConsent />} />
        </Route>
      </Route>

      <Route element={<ProtectedRoute roles={['admin']} />}>
        <Route element={<DashboardLayout />}>
          <Route path="/admin/dashboard" element={<AdminDashboard />} />
          <Route path="/admin/schools" element={<Schools />} />
        </Route>
      </Route>

      <Route element={<ProtectedRoute roles={['counsellor']} />}>
        <Route element={<DashboardLayout />}>
          <Route path="/counsellor/dashboard" element={<CounsellorDashboard />} />
        </Route>
      </Route>
    </Routes>
  )
}
