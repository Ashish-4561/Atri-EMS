# System Architecture

## Architectural Principles

1. **Strict Separation of Concerns:**
   - **Frontend (React + TypeScript):** Presentation, client-side routing, form validation, and REST API consumption.
   - **Backend (FastAPI):** Business logic, Pydantic validation, JWT verification, backend-enforced RBAC, and transactional orchestration.
   - **Database (PostgreSQL + SQLAlchemy 2.x + Alembic):** Relational integrity, foreign keys, indexes, constraints, and schema versioning.
2. **Independent System:** Zero dependencies on the legacy Google Apps Script application or Google Sheets.
3. **API-First & Client-Independent Design:** Versioned REST endpoints under `/api/v1` with stateless JWT Bearer authentication and standard JSON contracts so Stage 2 mobile clients can reuse the exact same backend and PostgreSQL database.

## Backend Layered Structure (`backend/app/`)

- `core/`: `config.py`, `security.py` (Argon2id & PyJWT).
- `api/deps.py`: Session dependency, Bearer JWT authentication, `require_roles(...)`.
- `api/v1/endpoints/`: `health.py`, `auth.py`, `organization_saas.py`, `roles.py`, `dashboard.py`, `branches.py`, `departments.py`, `designations.py`, `employees.py`, `users.py`, `task_sessions.py`, `tasks.py`, `checklists.py`, `attachments.py`, `verifications.py`, `audit_logs.py`, `fms.py`, `reports.py`, `notifications.py`, `automation.py`, `ai.py`.
- `models/`: `SubscriptionPlan`, `Organization`, `Role`, `User`, `RefreshToken`, `Branch`, `Department`, `Designation`, `Employee`, `UserBranchScope`, `TaskSession`, `TaskRecurrenceRule`, `Task`, `TaskAssignment`, `TaskProgressUpdate`, `TaskSubmission`, `TaskSubmissionAttachment`, `TaskActivityLog`, `ChecklistTemplate`, `ChecklistTemplateItem`, `ChecklistInstance`, `ChecklistInstanceItem`, `AuditLog`, `FmsFlowTemplate`, `FmsStageTemplate`, `FmsFlowInstance`, `FmsStageInstance`, `FmsStageAttachment`, `Notification`, `NotificationPreference`, `AutomationJob`, `AutomationJobRun`, `ReminderDeliveryLog`, `EscalationRule`, `EscalationEvent`, `EmailDeliveryLog`, `AiConversation`, `AiMessage`.
- `schemas/`: Pydantic v2 DTOs (`auth.py`, `common.py`, `dashboard.py`, `organization.py`, `tasks.py`, `checklists.py`, `verification_audit.py`, `fms.py`, `reports.py`, `automation.py`, `ai.py`).
- `services/`: `auth_service.py`, `dashboard_service.py`, `organization_service.py`, `user_service.py`, `task_service.py`, `task_execution_service.py`, `checklist_service.py`, `attachment_service.py`, `verification_service.py`, `audit_service.py`, `fms_service.py`, `report_service.py`, `export_service.py`, `email_service.py`, `notification_service.py`, `automation_service.py`, `ai_service.py`, `pagination.py`, `errors.py`.

## Execution, Delegation & Activity Design

- **Execution vs. Verification:** Employees can start tasks, record 0–100% progress updates with notes, upload evidence (`JPG`/`JPEG`/`PNG`/`WEBP`/`PDF` verified via binary magic bytes), and submit/resubmit for verification. Progress updates never auto-approve tasks, reviewers cannot approve/reject their own work, and only authorized managers in branch/department scope can approve or reject (with required reason).
- **Delegation Integrity:** Delegating or reassigning a task validates that the target employee is active and belongs to the permitted branch/department, preserves `previous_employee_id` and `reason` in `task_assignments`, sets `tasks.is_delegated`, and appends to `task_activity_logs`.
- **Database-Backed Timeline & Centralized Audit:** `TaskActivityLog` captures task-level history, while `AuditLog` (`audit_logs`) records an immutable, append-only centralized trail across authentication, user/role administration, organization changes, task lifecycle, checklists, evidence access, and verifications with sensitive key redaction.
- **Evidence Storage Security:** Files are saved under configurable `UPLOAD_DIR` (`storage/uploads` outside app source) using UUID filenames; download/preview streams files via `/api/v1/attachments/{attachment_id}/download` with full task-scope RBAC and never exposes filesystem paths.

## Frontend Architecture (`frontend/src/`)

- `api/client.ts` + `context/AuthContext.tsx` + `routes/ProtectedRoute.tsx`.
- `components/layout/`: `AppShell`, `Sidebar`, `TopBar`.
- `components/ui/`: `Modal`, `Pagination`, `PageHeader`, `FilterBar`, `StatusBadge`.
- `components/tasks/`: `TaskBadges`, `TaskViews`, `RecurrencePanel`, `TaskExecutionModal`, `EvidenceAttachmentList`.
- `components/reports/`: `MisShared` (`MisFilterBar`, `MisKpiCard`, `MisChartCard`, `FormulaReferenceBox`).
- `pages/`: `LandingPage`, `RegisterOrganizationPage`, `LoginPage`, `OverviewPage`, `MyTasksPage`, `TasksPage`, `ChecklistsPage`, `FmsPage`, `ReportsPage`, `NotificationsPage`, `AutomationPage`, `AiAssistantPage`, `AiSettingsPage`, `VerificationPage`, `VerificationHistoryPage`, `AuditLogsPage`, `SessionsPage`, `BranchesPage`, `DepartmentsPage`, `DesignationsPage`, `EmployeesPage`, `UsersPage`, `RolesPage`, `AccountPage`.

## Multi-Organization Tenant Isolation (`Atri EMS`)

- **Organization Scoping:** Every tenant-owned record (`users`, `branches`, `departments`, `designations`, `employees`, `task_sessions`, `tasks`, `checklist_templates`, `checklist_instances`, `fms_flow_templates`, `fms_flow_instances`, `audit_logs`, `notifications`, `escalation_rules`, `escalation_events`, `ai_conversations`) carries `organization_id` (`FK -> organizations.id`).
- **Backend Enforcement:** JWT access tokens carry `org_id` verified against active `User.organization_id` inside `get_current_user`; all read/write/export/scheduler/AI queries filter strictly by `organization_id == actor.organization_id` (and reject cross-tenant foreign-key references).
- **Subscription-Ready Foundation:** `subscription_plans` and `organizations.subscription_status` are modeled cleanly for future billing integration, with all newly registered organizations currently active and unrestricted.

## Local AI Assistant Architecture (`ai_service.py`)

- **Local-Only Runtime:** Connects via `httpx` to Ollama (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`) using zero paid external AI APIs.
- **Controlled Data Access:** Rejects SQL-generation/mutation prompts upfront, checks RBAC branch/department/employee scopes via `report_service._resolve_scope`, gathers sanitized aggregates through predefined service functions, passes recent `ai_messages` context from `ai_conversations`, logs `ai_assistant.queried` to `audit_logs`, and handles offline/disabled states gracefully via `503 Service Unavailable`.
