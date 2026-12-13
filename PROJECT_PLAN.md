# Project Plan – Atri EMS (Multi-Organization Employee Management System)

This project is built incrementally in clearly separated phases. No phase starts until the previous phase is implemented, tested, documented, and approved.

## Platform Strategy

- **Stage 1 (Initial Focus – Web Application):** Develop the platform strictly as a responsive, browser-based website using React, TypeScript, and Vite, backed by FastAPI (Python) and PostgreSQL. The web UI must work cleanly across desktop, laptop, tablet, and mobile browsers.
- **Stage 2 (Later – Mobile Applications):** Native Android (and iOS if required) applications will be considered only after the web platform is completed and tested. No Android or iOS app code will be built during the initial phases.
- **Backend API Independence:** All FastAPI REST APIs and PostgreSQL schemas remain frontend-agnostic so future mobile clients can connect to the same backend and database without rework.

## Development Phases

### Phase 1: Foundation, Database Setup and Authentication *(Completed)*
- FastAPI, PostgreSQL 17, Alembic (`0001_initial_auth_rbac`), Argon2id + JWT authentication, 5-role RBAC, and light-theme React shell.

### Phase 2: Organization Structure *(Completed)*
- Branches, Departments, Designations, Employees, User Management & Role Assignment (`0002_organization_structure`).

### Phase 3: Task Management and Daily Checklists *(Completed)*
- Configurable sessions, Task CRUD, List/Kanban/Calendar views, Recurring schedules, and Daily Checklists (`0003_tasks_and_checklists`).

### Phase 4: Task Execution and Delegation *(Completed)*
- Employee Task Workspace (`/my-tasks`), start task, validated 0–100% progress updates & execution notes (`task_progress_updates`).
- Completion submission, rejection with required reason, and resubmission history (`task_submissions`).
- Authorized manager Task Delegation & Reassignment (`task_assignments` with previous assignee, delegation reason, and assignment type).
- Database-backed Activity Timeline (`task_activity_logs`) and Role-Scoped Execution Dashboard (`/api/v1/dashboard/execution-summary`, `0004_task_execution_delegation`).

### Phase 5: Verification and Audit *(Completed)*
- Verification Queue (`/verifications`), Detailed Task Verification, and Verification History (`/verification-history`) preserving archived and reassigned tasks.
- Secure Evidence Attachments (`task_submission_attachments`, `0005_verification_evidence_audit`) with binary magic-byte validation (`JPG`, `JPEG`, `PNG`, `WEBP`, `PDF`), file size cap, UUID filenames outside app source, and authenticated download/preview.
- Immutable Centralized Audit Logging (`audit_logs`, `/audit-logs`) tracking auth, user/role management, org CRUD, tasks, checklists, evidence, verifications, and FMS operations with secret/token redaction and strict employee exclusion (`403`).
- FMS (Flow Management System) & Stage Forms (`/fms`, `0006_fms_management`): seeded Customer Repair, Hallmarking & QC, Bridal/Custom Order, and Inter-Branch Stock Transfer flow blueprints plus custom template/form builder, sequential SLA-tracked stage advancement, branch/department/employee scoping, and stage evidence attachments.

### Phase 6: Reports and MIS *(Completed)*
- MIS Management Overview, Task Performance, Employee Performance, Branch Comparison, Department Comparison, Daily Checklist Reports, Verification Activity Reports, and FMS Workflow Reports (`/api/v1/reports/*` & `/reports/:section`).
- Interactive Recharts visualizations (pie, line trends, bar comparisons), date presets (`today`, `yesterday`, `this_week`, `this_month`, `previous_month`, `custom`), backend role-scoped permissions, documented metric formulas, and formatted CSV, Excel `.xlsx`, and PDF exports (`/api/v1/reports/export`).

### Phase 7: Automation and Notifications *(Completed)*
- In-app Notification Center (`/notifications`, `/notification-preferences`), TopBar notification bell with live unread badge, user email/in-app preferences, and `/api/v1/notifications/*`.
- Automated FastAPI `lifespan` scheduler (`Asia/Kolkata` timezone) protected by PostgreSQL advisory locks (`pg_try_advisory_lock` / `pg_advisory_unlock`) running recurring task generation, daily checklist generation, due-date/overdue reminder sweeps, and escalation rule evaluation (`/api/v1/automation/*` & `/automation/*`).
- Optional SMTP email channel with delivery logging (`email_delivery_logs`), deduplication (`reminder_delivery_logs`), and graceful unconfigured/error handling.

### Phase 8: Local AI Assistant, Final Integration and Verification *(Completed – Local Application)*
- Role-scoped, strictly read-only Local AI Assistant powered by Ollama (`llama3.1:8b`), `/api/v1/ai/*`, per-user conversation history (`0008_ai_assistant`), `/ai-assistant` chat UI, and Admin-only `/ai-settings` diagnostics.
- Full Phases 1–8 backend Pytest (PostgreSQL 17), frontend TypeScript/Vite build + Vitest verification, and local runbook documentation (excluding cloud deployment by design).

### Atri EMS Rebranding & Multi-Organization SaaS Foundation *(Completed)*
- Rebranded platform to **Atri EMS – Employee Management System** while preserving all Phases 1–8 operational features.
- Added public landing page (`/`), organization registration (`/register`, `/api/v1/auth/register-organization`), `Organization` & `SubscriptionPlan` SaaS schema (`0009_multi_organization_saas`) with unrestricted active access (future billing/trial deferred), legacy Dhanraj record migration into an isolated organization, and strict backend tenant isolation (`organization_id`) across every module.
