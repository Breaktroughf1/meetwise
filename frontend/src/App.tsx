import { Route, Routes } from 'react-router'
import { AppShell } from './components/AppShell'
import { LoginPage } from './features/auth/LoginPage'
import { AcceptInvitePage } from './features/workspaces/AcceptInvitePage'
import { WorkspacePage } from './features/workspaces/WorkspacePage'
import { WorkspacesPage } from './features/workspaces/WorkspacesPage'
import { WelcomePage } from './features/auth/WelcomePage'
import { AskPage } from './features/ask/AskPage'
import { SharedNotesPage } from './features/sharing/SharedNotesPage'
import { UnsubscribePage } from './features/settings/UnsubscribePage'
import { TermsPage } from './pages/TermsPage'
import { PricingPage } from './pages/PricingPage'
import { MetricsPage } from './features/admin/MetricsPage'
import { ProtectedRoute, PublicOnlyRoute } from './features/auth/ProtectedRoute'
import { RegisterPage } from './features/auth/RegisterPage'
import { ResetPage } from './features/auth/ResetPage'
import { UpdatePasswordPage } from './features/auth/UpdatePasswordPage'
import { MeetingPage } from './features/meetings/MeetingPage'
import { NewMeetingPage } from './features/meetings/NewMeetingPage'
import { SettingsPage } from './features/settings/SettingsPage'
import { TasksPage } from './features/tasks/TasksPage'
import { TemplatesPage } from './features/templates/TemplatesPage'
import { DashboardPage } from './pages/DashboardPage'
import { MeetingsPage } from './pages/MeetingsPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { PrivacyPage } from './pages/PrivacyPage'
import { MfaPage } from './features/auth/MfaPage'

export default function App() {
  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/reset" element={<ResetPage />} />
      </Route>
      <Route path="/reset/update" element={<UpdatePasswordPage />} />
      <Route path="/mfa" element={<MfaPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/pricing" element={<PricingPage />} />
      <Route path="/s/:token" element={<SharedNotesPage />} />
      <Route path="/unsubscribe" element={<UnsubscribePage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/welcome" element={<WelcomePage />} />
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="/meetings" element={<MeetingsPage />} />
          <Route path="/meetings/new" element={<NewMeetingPage />} />
          <Route path="/meetings/:id" element={<MeetingPage />} />
          <Route path="/tasks" element={<TasksPage />} />
          <Route path="/templates" element={<TemplatesPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/ask" element={<AskPage />} />
          <Route path="/workspaces" element={<WorkspacesPage />} />
          <Route path="/workspaces/:id" element={<WorkspacePage />} />
          <Route path="/invite/:token" element={<AcceptInvitePage />} />
          <Route path="/admin/metrics" element={<MetricsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
