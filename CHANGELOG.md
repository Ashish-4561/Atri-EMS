# Changelog

All notable changes to this project will be documented in this file.

## [0.9.0] - 2026-12-08 (Atri EMS Multi-Organization SaaS Foundation)

### Added
- **Multi-Organization & Subscription-Ready Database (`0009_multi_organization_saas`):** Added `subscription_plans` and `organizations`, added indexed `organization_id` columns across tenant entities, converted global business-code unique indexes to `(organization_id, ...)` composite unique constraints, and migrated legacy Dhanraj data cleanly into an isolated preserved organization record.
- **Public Landing & Organization Registration (`/`, `/register`, `/api/v1/auth/register-organization`, `/api/v1/organization/current`):** Built public Atri EMS landing page and customer organization registration (creating organization, Super Admin owner account, starter sessions/escalation rules, audit log, and immediate authenticated dashboard redirect) with unrestricted active access and billing/trial countdown deferred.
- **Strict Tenant Isolation & Rebranding:** Enforced `org_id` JWT verification and `organization_id` filtering across all backend services, automation scheduler loops, MIS exports, email footers, AI prompts, and React UI (`Atri EMS`).
- **Verification:** Passed `36/36` Pytest tests against PostgreSQL 17, `tsc -b && vite build`, and `28/28` Vitest tests (`9/9` files).

## [0.8.0] - 2026-12-03 (Phase 8 Completed)

### Added
- **Local AI Runtime Integration (Ollama):** Added environment-driven configuration (`AI_ENABLED`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL=llama3.1:8b`, `OLLAMA_TIMEOUT_SECONDS`) in `config.py` and `.env.example` with zero paid AI APIs and graceful `503 Service Unavailable` offline/disabled fallbacks.
- **Database Migration (`0008_ai_assistant`):** Added `ai_conversations` and `ai_messages` for per-user conversation threads and contextual follow-ups without duplicating or altering Phases 1–7 tables.
- **Controlled Read-Only AI Data Layer & API (`/api/v1/ai/*`):** Implemented `ai_service.py` and `endpoints/ai.py` enforcing JWT auth, strict RBAC (`super_admin`, `admin`, `branch_manager`, `department_manager`, `employee`), branch/department/employee isolation, imperative write & raw SQL guards, credential stripping, and `ai_assistant.queried` audit logging across 10 operational intents.
- **AI Assistant & Admin Diagnostics UI:** Added `AiAssistantPage` (`/ai-assistant`) with role-tailored prompt suggestions, user/AI message bubbles, scope indicators, conversation history, and offline alert banners, plus Admin/Super-Admin `AiSettingsPage` (`/ai-settings`) with live connection testing.
- **Final Verification & Docs:** Verified full Phases 1–8 backend (`34/34` Pytest passed against PostgreSQL 17), frontend (`tsc -b && vite build`, `9/9` Vitest files / `27/27` tests passed), and local Ollama setup/troubleshooting docs.

## [0.7.0] - 2026-12-02 (Phase 7 Completed)

### Added
- **Database Migration (`0007_automation_notifications`):** Added `notifications`, `notification_preferences`, `automation_jobs`, `automation_job_runs`, `reminder_delivery_logs`, `escalation_rules`, `escalation_events`, and `email_delivery_logs`, plus seeded defaults (`task_recurrence_generator`, `daily_checklist_generator`, `deadline_reminders`, `escalation_evaluator`, and 4 default escalation rules).
- **In-App Notification Center (`/api/v1/notifications/*`, `/notifications`, `/notification-preferences`):** Per-user unread counts, category filtering, read/mark-all-read tracking, channel preference controls, and real-time triggers across tasks, checklists, verifications, and FMS stage handoffs.
- **PostgreSQL Advisory-Locked Scheduler & Automation API (`/api/v1/automation/*`, `/automation*`):** FastAPI `lifespan` scheduler using `ZoneInfo("Asia/Kolkata")` and `pg_try_advisory_lock`/`pg_advisory_unlock`, automated task recurrence & daily checklist generation, deduplicated deadline/overdue reminders, configurable escalation rules/events (never auto-approving), optional SMTP email delivery logs, and audit trail integration.
- **Verification:** Passed backend Pytest suite (`31 passed`) and frontend TypeScript/Vite build + Vitest suite.

## [0.6.0] - 2026-12-02 (Phase 6 Completed)
### Added
- Backend MIS & Reports API (`/api/v1/reports/overview`, `tasks`, `employees`, `branches`, `departments`, `checklists`, `verification`, `fms`) using SQL projections and documented metric formulas with no duplicated business tables.
- Multi-format MIS export endpoint (`/api/v1/reports/export`) supporting CSV, Excel `.xlsx` (`openpyxl`), and Landscape PDF (`fpdf2`) with report title, date range, scope metadata, timestamps, permission enforcement, and `report.exported` audit logging.
- Frontend `ReportsPage` (`/reports/:section`) and `MisShared` components with Recharts charts (`PieChart`, `LineChart`, `BarChart`), preset/custom date filtering, and export triggers.
- Backend PostgreSQL test suite (`tests/test_reports_mis_api.py`) and frontend Vitest suite (`src/ReportsAndMis.test.tsx`).

## [0.5.1] - 2026-12-02 (FMS & Stage Forms Added to Phase 5)
### Added
- Alembic migration `0006_fms_management` adding `fms_flow_templates`, `fms_stage_templates`, `fms_flow_instances`, `fms_stage_instances`, and `fms_stage_attachments`.
- Idempotent seed blueprints (`REPAIR-FLOW`, `HALLMARK-QC`, `BRIDAL-ORDER`, `STOCK-TRANSFER`) in `app.db.seed`.
- FMS & Stage Forms REST API (`/api/v1/fms/*`), dynamic field validation (`text`, `number`, `date`, `dropdown`, `checkbox`, `file`), SLA deadline tracking, sequential stage advancement, stage evidence uploads/downloads, and centralized audit logging.
- Frontend `FmsPage` (`/fms`) featuring Active Flows, sequential Stage Form execution & evidence uploads, Flow Templates & Stage Form Builder UI, and `Fms.test.tsx`.

## [0.5.0] - 2026-12-02 (Phase 5 Completed)
### Added
- Phase 5 Alembic migration `0005_verification_evidence_audit` adding `task_submission_attachments` and `audit_logs`.
- Secure evidence attachment upload/download endpoints (`/api/v1/tasks/{task_id}/attachments`, `/api/v1/attachments/{attachment_id}/download`) verifying binary magic headers (JPG/JPEG/PNG/WEBP/PDF), enforcing max upload size, sanitizing storage keys outside app source, and hiding server paths.
- Verification Queue (`/api/v1/verifications/queue`) and Verification History (`/api/v1/verifications/history`) endpoints preserving full submission history across rejections, reassignments, and archived tasks.
- Immutable Centralized Audit Logging (`audit_service.record_audit`, `/api/v1/audit-logs`) across Phases 1–5 actions with automatic secret/password/token redaction and strict employee access denial (`403`).
- Frontend `VerificationPage` (`/verifications`), `VerificationHistoryPage` (`/verification-history`), `AuditLogsPage` (`/audit-logs`), shared `EvidenceAttachmentList` preview/download component, evidence upload inside `TaskExecutionModal`, and Phase 5 verification/audit feeds on `OverviewPage`.
- Backend PostgreSQL 17 test suite (`tests/test_verifications_evidence_audit_api.py` + Postgres migration round-trip) and frontend Vitest suite (`src/VerificationAndAudit.test.tsx`).

## [0.4.0] - 2026-12-02 (Phase 4 Completed)
### Added
- Phase 4 Alembic migration `0004_task_execution_delegation` enhancing `tasks` and `task_assignments` and adding `task_progress_updates`, `task_submissions`, and `task_activity_logs`.
- Task execution, delegation, submission, rejection/resubmission, approval, and timeline APIs under `/api/v1/tasks/{task_id}/*` plus `/api/v1/dashboard/execution-summary`.
- Employee Task Workspace (`MyTasksPage`), reusable `TaskExecutionModal` (execution controls, progress slider & notes, submission/resubmission, manager approval/rejection, delegation, activity timeline, submission history, ownership history), and updated role-scoped `OverviewPage`.
- Backend Pytest suite (`tests/test_execution_delegation_api.py`) and frontend Vitest suite (`src/ExecutionAndDelegation.test.tsx`).

## [0.3.0] - 2026-12-02 (Phase 3 Completed)
### Added
- Task Management, Configurable Sessions, Recurring Task Schedules, and Daily Checklists (`0003_tasks_and_checklists`).

## [0.2.0] - 2026-12-02 (Phase 2 Completed)
### Added
- Organization structure models, Alembic migration `0002_organization_structure`, CRUD/search/filter/pagination APIs, and frontend pages.

## [0.1.0] - 2026-12-02 (Phase 1 Completed)
### Added
- Initial documentation, FastAPI + PostgreSQL + Alembic foundation (`0001_initial_auth_rbac`), Argon2id + JWT authentication, 5-role RBAC, and React + TypeScript + Vite shell.
