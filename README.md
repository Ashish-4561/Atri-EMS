# Atri EMS – Employee Management System

Centralized, multi-organization SaaS Employee & Operations Management System (**Atri EMS**) built with React, TypeScript, Vite, FastAPI, SQLAlchemy 2.x, and PostgreSQL 17.

## Overview

Stage 1 delivers a responsive, browser-based web application (React + TypeScript + Vite) backed by an independent FastAPI + PostgreSQL 17 REST API (`/api/v1`) designed to support future Stage 2 mobile clients without backend rework.

### Implemented Modules
- **Phase 1:** Argon2id + JWT authentication, refresh token rotation/revocation, 5-role RBAC (`super_admin`, `admin`, `branch_manager`, `department_manager`, `employee`), Overview, Roles & Access, Account & Security.
- **Phase 2:** Branch Management, Department Management, Designation Management, Employee Management (with reporting hierarchy & optional login provisioning), User Management & Role Assignment (with branch scope assignment).
- **Phase 3:** Task Management (List, Kanban Board, Calendar views), Configurable Daily Time Sessions (`11 AM – 3 PM`, `3 PM – 7 PM`, `Anytime`), Recurring Task Schedules (Daily/Weekly/Monthly with duplicate prevention), and Daily Checklists.
- **Phase 4:** Employee Task Workspace (`/my-tasks`), Task Execution (`start`, 0–100% progress updates & execution notes), Completion Submission & Resubmission (`task_submissions`), Manager Rejection with required reason & Approval, Task Delegation with branch/department validation & ownership history, Database-Backed Activity Timeline (`task_activity_logs`), and Role-Scoped Execution Dashboard (`/api/v1/dashboard/execution-summary`).
- **Phase 5:** Verification Queue (`/verifications`) & Detailed Task Verification with self-approval prevention, Evidence Attachments (`task_submission_attachments`, secure JPG/JPEG/PNG/WEBP/PDF upload/preview/download with magic-byte validation), Verification History (`/verification-history`) preserving archived & reassigned tasks, Immutable Centralized Audit Logs (`audit_logs`, `/audit-logs`) with sensitive-data redaction across Phases 1–5 actions, and **FMS (Flow Management System) & Stage Forms** (`/fms` — Customer Repair, Hallmarking QC, Bridal/Custom Order, Stock Transfer, custom template & stage form builder, sequential SLA stage tracking, and stage evidence).
- **Phase 6:** Reports and MIS Management (`/reports/*`) featuring MIS Overview Dashboard, Task/Employee/Branch/Department/Checklist/Verification/FMS reports computed from real PostgreSQL data, Recharts interactive charts, preset & custom date filters, role-based access enforcement, and formatted CSV, Excel XLSX & PDF exports.
- **Phase 7:** Automation and Notification Management (`/notifications`, `/notification-preferences`, `/automation`, `/automation/runs`, `/automation/escalations`) with in-app notifications, TopBar notification bell (`unread-notification-badge`), user channel preferences, PostgreSQL advisory-locked FastAPI `lifespan` background scheduler (`Asia/Kolkata`), automated recurring tasks & daily checklists, deadline/overdue reminder deduplication, escalation rules & events (without auto-approvals), optional SMTP email delivery logging, and full audit trail integration.
- **Phase 8:** Local AI Operations Assistant (`/ai-assistant`, `/ai-settings`, `/api/v1/ai/*`) powered by local **Ollama** (`llama3.1:8b` default for 16 GB RAM / RTX 3050 hardware profile) with zero paid cloud AI APIs, strict read-only PostgreSQL access via existing RBAC-scoped MIS/reporting services, per-user conversation persistence (`ai_conversations`, `ai_messages`), graceful offline handling (`503`), and admin Ollama diagnostics.
- **Atri EMS SaaS Foundation (`0009_multi_organization_saas`):** Rebranded UI & APIs to **Atri EMS**, added public landing page (`/`), organization registration (`/register`, `/api/v1/auth/register-organization`), strict backend tenant isolation (`organization_id`) across all operational modules, subscription-ready schema (`subscription_plans`, `organizations`, with unrestricted initial access and zero payment integration), and zero-loss migration preserving existing Dhanraj legacy records under their own organization.

## Technology Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Lucide React, Recharts
- **Backend:** Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, HTTPX
- **Database:** PostgreSQL 17 (`dhanraj_ops`)
- **Local AI Runtime:** Ollama (`llama3.1:8b` default, configured via environment variables)
- **Authentication:** JWT access/refresh tokens, Argon2id password hashing, backend-enforced RBAC
- **Testing:** Pytest (backend & API integration), Vitest & React Testing Library (frontend)

## Quick Start & Local Services

### 1. Local AI Setup (Ollama)
1. Install Ollama for Windows/Linux/macOS from https://ollama.com/download (no paid API keys required).
2. Pull the initial Llama 3.1 model matched to 16 GB RAM / 4 GB VRAM hardware:
   ```powershell
   ollama pull llama3.1:8b
   ```
3. Start the Ollama runtime (runs on `http://localhost:11434` by default):
   ```powershell
   ollama serve
   ```
4. Verify the model is listed locally:
   ```powershell
   ollama list
   ```
5. Configure environment variables in `.env` (from [.env.example](.env.example)):
   - `AI_ENABLED=true`
   - `OLLAMA_BASE_URL=http://localhost:11434`
   - `OLLAMA_MODEL=llama3.1:8b`
   - `OLLAMA_TIMEOUT_SECONDS=60`

### 2. FastAPI Backend (Port 8000)
```powershell
cd backend
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe -m app.db.seed
.venv\Scripts\uvicorn.exe app.main:app --host localhost --port 8000
```

### 3. React Frontend (Port 5173)
```powershell
cd frontend
npm install
npm run dev -- --host localhost --port 5173
```

## AI Security, Permissions & Troubleshooting

- **Strict Read-Only & RBAC Isolation:** The AI Assistant executes zero AI-generated SQL and zero write/mutation actions. Every inquiry passes through JWT authentication, RBAC validation, branch/department/employee scope checks, and sanitized report projections (`report_service`, `dashboard_service`, `verification_service`). Passwords, hashes, refresh tokens, and JWT secrets are never sent to Ollama.
- **Ollama Connection Troubleshooting:**
  - If `/ai-assistant` or **AI Configuration** (`/ai-settings`) reports `Local Ollama runtime is offline`, verify Ollama is running (`ollama serve`) and reachable at `OLLAMA_BASE_URL` (`http://localhost:11434/api/tags`).
  - If Ollama is online but `model_available` is `false`, run `ollama pull llama3.1:8b` (or update `OLLAMA_MODEL` in `.env` and restart FastAPI).
  - If running on lower VRAM/RAM, set `OLLAMA_MODEL=llama3.1:8b` or another locally pulled quantized Llama variant and raise `OLLAMA_TIMEOUT_SECONDS=120`. Operational modules (Tasks, Checklists, FMS, Verification, MIS, Automation) continue working normally even when Ollama is stopped.

## Documentation

- [Project Plan](PROJECT_PLAN.md)
- [Architecture](ARCHITECTURE.md)
- [Database Schema](DATABASE_SCHEMA.md)
- [Progress Log](PROGRESS.md)
- [Changelog](CHANGELOG.md)
