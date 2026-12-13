import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AccountPage } from "./pages/AccountPage";
import { AiAssistantPage } from "./pages/AiAssistantPage";
import { AiSettingsPage } from "./pages/AiSettingsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { AutomationPage } from "./pages/AutomationPage";
import { BranchesPage } from "./pages/BranchesPage";
import { ChecklistsPage } from "./pages/ChecklistsPage";
import { DepartmentsPage } from "./pages/DepartmentsPage";
import { DesignationsPage } from "./pages/DesignationsPage";
import { EmployeesPage } from "./pages/EmployeesPage";
import { FmsPage } from "./pages/FmsPage";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { MyTasksPage } from "./pages/MyTasksPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RegisterOrganizationPage } from "./pages/RegisterOrganizationPage";
import { ReportsPage } from "./pages/ReportsPage";
import { RolesPage } from "./pages/RolesPage";
import { SessionsPage } from "./pages/SessionsPage";
import { TasksPage } from "./pages/TasksPage";
import { UsersPage } from "./pages/UsersPage";
import { VerificationHistoryPage } from "./pages/VerificationHistoryPage";
import { VerificationPage } from "./pages/VerificationPage";
import { ProtectedRoute } from "./routes/ProtectedRoute";

function RootLandingOrDashboard() {
  const { isAuthenticated, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F7F8F6]">
        <div className="rounded-xl border border-[#E8ECE9] bg-white px-6 py-4 text-sm text-[#858D88] shadow-xs">
          Verifying session...
        </div>
      </div>
    );
  }
  if (!isAuthenticated) {
    return <LandingPage />;
  }
  return (
    <AppShell>
      <OverviewPage />
    </AppShell>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<RootLandingOrDashboard />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterOrganizationPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/dashboard" element={<OverviewPage />} />
          <Route path="/my-tasks" element={<MyTasksPage />} />
          <Route path="/tasks" element={<TasksPage />} />
          <Route path="/checklists" element={<ChecklistsPage />} />
          <Route path="/fms" element={<FmsPage />} />
          <Route path="/verification-history" element={<VerificationHistoryPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/reports/:section" element={<ReportsPage />} />
          <Route path="/notifications" element={<NotificationsPage initialTab="inbox" />} />
          <Route
            path="/notification-preferences"
            element={<NotificationsPage initialTab="preferences" />}
          />
          <Route path="/ai-assistant" element={<AiAssistantPage />} />
          <Route path="/branches" element={<BranchesPage />} />
          <Route path="/departments" element={<DepartmentsPage />} />
          <Route path="/designations" element={<DesignationsPage />} />
          <Route path="/employees" element={<EmployeesPage />} />
          <Route path="/account" element={<AccountPage />} />

          <Route
            element={
              <ProtectedRoute
                allowedRoles={["super_admin", "admin", "branch_manager", "department_manager"]}
              />
            }
          >
            <Route path="/verifications" element={<VerificationPage />} />
            <Route path="/audit-logs" element={<AuditLogsPage />} />
            <Route path="/automation" element={<AutomationPage initialTab="jobs" />} />
            <Route path="/automation/runs" element={<AutomationPage initialTab="runs" />} />
            <Route
              path="/automation/escalations"
              element={<AutomationPage initialTab="escalations" />}
            />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={["super_admin", "admin"]} />}>
            <Route path="/sessions" element={<SessionsPage />} />
            <Route path="/users" element={<UsersPage />} />
            <Route path="/ai-settings" element={<AiSettingsPage />} />
            <Route path="/roles" element={<RolesPage />} />
          </Route>
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
