# Database Schema

Primary database engine: **PostgreSQL 17** (`dhanraj_ops`) managed via **SQLAlchemy 2.x** and **Alembic**.

## Phases 1–3 Tables
- **Phase 1 (`0001_initial_auth_rbac`):** `roles`, `users`, `refresh_tokens`
- **Phase 2 (`0002_organization_structure`):** `branches`, `departments`, `designations`, `employees`, `user_branch_scopes`
- **Phase 3 (`0003_tasks_and_checklists`):** `task_sessions`, `task_recurrence_rules`, `tasks`, `task_assignments`, `checklist_templates`, `checklist_template_items`, `checklist_instances`, `checklist_instance_items`

---

## Phase 4 Additions & Tables (`0004_task_execution_delegation`)

### Additions to `tasks`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `progress_percent` | `INTEGER` | NOT NULL, DEFAULT `0`, CHECK `0..100` | Current completion percentage |
| `is_delegated` | `BOOLEAN` | NOT NULL, DEFAULT `false`, INDEX | Whether task has been delegated |
| `started_at` | `TIMESTAMPTZ` | NULL | Timestamp when execution started |
| `submitted_by_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | User who submitted for verification |
| `rejected_at` | `TIMESTAMPTZ` | NULL | Most recent rejection timestamp |
| `rejected_by_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | Manager who rejected |
| `rejection_reason` | `TEXT` | NULL | Latest rejection remarks |

### Additions to `task_assignments`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `previous_employee_id` | `UUID` | FK -> `employees.id` (SET NULL), NULL, INDEX | Previous assignee before delegation/reassignment |
| `assignment_type` | `VARCHAR(30)` | NOT NULL, DEFAULT `'assigned'` | `assigned`, `delegated`, or `reassigned` |
| `reason` | `TEXT` | NULL | Reason for delegation or reassignment |

### `task_progress_updates`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | Progress update ID |
| `task_id` | `UUID` | FK -> `tasks.id` (CASCADE), NOT NULL, INDEX | Parent task |
| `progress_percent` | `INTEGER` | NOT NULL, CHECK `0..100` | Reported completion percentage |
| `notes` | `TEXT` | NOT NULL | Execution update notes |
| `created_by_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | User who logged update |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT now() | Update timestamp |

### `task_submissions`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | Submission record ID |
| `task_id` | `UUID` | FK -> `tasks.id` (CASCADE), NOT NULL, INDEX | Parent task |
| `submission_number` | `INTEGER` | NOT NULL, UNIQUE(`task_id`, `submission_number`) | Sequential submission attempt (`1, 2, ...`) |
| `submitted_by_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | Submitting user |
| `submitted_by_employee_id` | `UUID` | FK -> `employees.id` (SET NULL), NULL | Submitting employee |
| `submitted_at` | `TIMESTAMPTZ` | NOT NULL | Submission timestamp |
| `submission_notes` | `TEXT` | NULL | Notes included with submission |
| `review_status` | `VARCHAR(30)` | NOT NULL | `pending_review`, `approved`, `rejected` |
| `reviewed_by_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | Reviewing manager |
| `reviewed_at` | `TIMESTAMPTZ` | NULL | Review timestamp |
| `review_remarks` | `TEXT` | NULL | Manager remarks / rejection reason |

### `task_activity_logs`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | Activity log ID |
| `task_id` | `UUID` | FK -> `tasks.id` (CASCADE), NOT NULL, INDEX | Parent task |
| `activity_type` | `VARCHAR(40)` | NOT NULL, INDEX | Lifecycle event code |
| `description` | `TEXT` | NOT NULL | Human-readable event description |
| `actor_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL, INDEX | User who performed the action |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, INDEX, DEFAULT now() | Event timestamp |

---

## Phase 5 Tables (`0005_verification_evidence_audit`)

### `task_submission_attachments`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | Attachment UUID |
| `task_id` | `UUID` | FK -> `tasks.id` (CASCADE), NOT NULL, INDEX | Parent task |
| `submission_id` | `UUID` | FK -> `task_submissions.id` (SET NULL), NULL, INDEX | Linked submission attempt |
| `original_filename` | `VARCHAR(255)` | NOT NULL | Sanitized user filename |
| `stored_filename` | `VARCHAR(255)` | NOT NULL, UNIQUE | Server-generated UUID filename |
| `storage_backend` | `VARCHAR(30)` | NOT NULL, DEFAULT `'local'` | Storage adapter (`local`) |
| `storage_key` | `VARCHAR(512)` | NOT NULL | Relative key within configured `UPLOAD_DIR` |
| `content_type` | `VARCHAR(100)` | NOT NULL | Verified MIME type (`image/jpeg`, `image/png`, `image/webp`, `application/pdf`) |
| `file_size_bytes` | `INTEGER` | NOT NULL | Binary byte length |
| `uploaded_by_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | Uploading user |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT now() | Upload timestamp |

### `audit_logs`
| Column | Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | Audit record UUID |
| `event_type` | `VARCHAR(60)` | NOT NULL, INDEX | Event category (`user.login`, `task.approved`, etc.) |
| `entity_type` | `VARCHAR(50)` | NOT NULL, INDEX | Affected entity type (`user`, `branch`, `task`, etc.) |
| `entity_id` | `UUID` | NULL, INDEX | Affected entity UUID |
| `actor_user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL, INDEX | Acting user UUID |
| `actor_email` | `VARCHAR(255)` | NULL | Snapshot actor email |
| `actor_name` | `VARCHAR(150)` | NULL | Snapshot actor full name |
| `branch_id` | `UUID` | FK -> `branches.id` (SET NULL), NULL, INDEX | Scoped branch |
| `department_id` | `UUID` | FK -> `departments.id` (SET NULL), NULL, INDEX | Scoped department |
| `description` | `TEXT` | NOT NULL | Human-readable event description |
| `changes_json` | `JSON` | NULL | Sanitized before/after payload (passwords/tokens redacted) |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, INDEX, DEFAULT now() | Immutable creation timestamp |

---

## Phase 5 FMS Extension Tables (`0006_fms_management`)

- `fms_flow_templates`: Reusable flow blueprints (`code`, `name`, `category`, optional `branch_id`, `is_active`). Seeded with `REPAIR-FLOW`, `HALLMARK-QC`, `BRIDAL-ORDER`, `STOCK-TRANSFER`.
- `fms_stage_templates`: Ordered stages (`step_order`, `owner_role_code`, `department_id`, `sla_hours`, `requires_evidence`, `form_fields_json`).
- `fms_flow_instances`: Active/completed flows (`flow_number`, `template_id`, `title`, `reference_code`, `customer_or_vendor`, `priority`, `branch_id`, `department_id`, `current_stage_order`, `status`, `started_at`, `completed_at`).
- `fms_stage_instances`: Per-stage execution, SLA `due_at`, `assigned_employee_id`, immutable `form_schema_json` snapshot, `form_data_json`, `handoff_notes`, and completion metadata.
- `fms_stage_attachments`: Magic-byte-validated evidence files stored in `UPLOAD_DIR/fms/<flow_id>/` via UUID filenames.

---

## Phase 6 Reporting & MIS Notes

No additional database tables or migrations were required for Phase 6. All MIS dashboards, KPIs, trends, and exports aggregate directly across the existing indexed PostgreSQL 17 tables (`branches`, `departments`, `employees`, `users`, `tasks`, `task_assignments`, `task_submissions`, `checklist_instances`, `checklist_instance_items`, `fms_flow_instances`, `fms_stage_instances`, and `audit_logs`).

## Phase 7 Tables (`0007_automation_notifications`)

- **`notifications`**: Per-user in-app notifications (`user_id`, `category`, `notification_type`, `title`, `message`, `entity_type`, `entity_id`, `action_url`, `is_read`, `read_at`, `created_at`).
- **`notification_preferences`**: Per-user channel preferences (`in_app_enabled`, `email_enabled`, `notify_task_assignments`, `notify_task_reminders`, `notify_verifications`, `notify_checklists`, `notify_fms`, `notify_escalations`, `quiet_hours_start`, `quiet_hours_end`).
- **`automation_jobs`**: Scheduled job configurations (`job_key`, `name`, `description`, `interval_minutes`, `schedule_time_local`, `is_enabled`, `last_run_at`, `next_run_at`, `last_status`, `last_summary`).
- **`automation_job_runs`**: Historical execution audit records (`job_id`, `triggered_by`, `status`, `started_at`, `finished_at`, `items_processed`, `items_created`, `summary`, `error_message`).
- **`reminder_delivery_logs`**: Idempotent deduplication ledger (`dedupe_key`, `entity_type`, `entity_id`, `recipient_user_id`, `reminder_type`, `delivered_at`).
- **`escalation_rules`**: Configurable escalation policies (`name`, `trigger_type`, `delay_hours`, `branch_id`, `department_id`, `notify_roles`, `is_active`).
- **`escalation_events`**: Recorded escalation alerts linked to rules and overdue items (`rule_id`, `entity_type`, `entity_id`, `severity`, `status`, `message`, `acknowledged_by`, `acknowledged_at`, `resolved_at`).
- **`email_delivery_logs`**: Outbound SMTP notification logs (`recipient_email`, `recipient_user_id`, `subject`, `template_key`, `status`, `error_message`, `dedupe_key`, `sent_at`).

---

## Phase 8 Tables (`0008_ai_assistant`)

- **`ai_conversations`**: Per-user AI chat conversation threads (`id`, `user_id` FK -> `users.id` ON DELETE CASCADE, `title`, `is_archived`, `created_at`, `updated_at`). Strictly scoped so users only view, continue, or archive their own threads.
- **`ai_messages`**: Stored AI conversation turns (`id`, `conversation_id` FK -> `ai_conversations.id` ON DELETE CASCADE, `role` CHECK `('user', 'assistant')`, `content`, `intent_key`, `model_name`, `context_summary` JSON with sanitized scope/date citations, `created_at`).

---

## Multi-Organization SaaS Extension (`0009_multi_organization_saas`)

- **`subscription_plans`**: Future-ready plan tiers (`code` unique: `standard`, `starter`, `growth`, `enterprise`; `max_branches`, `max_employees`, `max_users`, `features_json`, `is_active`). No billing or quota enforcement is active yet.
- **`organizations`**: Tenant workspace records (`id`, `name`, `slug` unique, `owner_name`, `business_email`, `phone_number`, `subscription_plan_id` FK -> `subscription_plans.id`, `subscription_status`, nullable `trial_ends_at` / `subscription_starts_at` / `subscription_ends_at`, `is_active`).
- **Tenant Isolation Columns & Composite Uniques:** Added indexed `organization_id` FK columns across tenant-scoped root tables (`users`, `branches`, `departments`, `designations`, `employees`, `task_sessions`, `task_recurrence_rules`, `tasks`, `checklist_templates`, `checklist_instances`, `fms_flow_templates`, `fms_flow_instances`, `audit_logs`, `notifications`, `escalation_rules`, `escalation_events`, `email_delivery_logs`, `ai_conversations`), converted business-code unique indexes (`branches.code`, `departments.code`, `designations.code`, `employees.employee_code`, `employees.email`, `task_sessions.code`, `tasks.task_code`, `checklist_templates.code`, `fms_flow_templates.code`, `fms_flow_instances.flow_number`, `escalation_rules.code`) to `(organization_id, ...)` composite unique constraints, and backfilled existing Dhanraj Jain Jewellers records into a dedicated organization row without data loss.
