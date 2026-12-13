from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite+pysqlite:///{db_path.as_posix()}"

    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # Override env.py config URL by passing via environment / config option
    from app.core.config import get_settings

    original_url = get_settings().database_url
    get_settings().database_url = db_url
    try:
        command.upgrade(alembic_cfg, "head")
        engine = create_engine(db_url)
        tables = set(inspect(engine).get_table_names())
        assert {
            "roles",
            "users",
            "refresh_tokens",
            "branches",
            "departments",
            "designations",
            "employees",
            "user_branch_scopes",
            "task_sessions",
            "task_recurrence_rules",
            "tasks",
            "task_assignments",
            "task_progress_updates",
            "task_submissions",
            "task_activity_logs",
            "checklist_templates",
            "checklist_template_items",
            "checklist_instances",
            "checklist_instance_items",
            "task_submission_attachments",
            "audit_logs",
            "fms_flow_templates",
            "fms_stage_templates",
            "fms_flow_instances",
            "fms_stage_instances",
            "fms_stage_attachments",
            "notifications",
            "notification_preferences",
            "automation_jobs",
            "automation_job_runs",
            "reminder_delivery_logs",
            "escalation_rules",
            "escalation_events",
            "email_delivery_logs",
            "ai_conversations",
            "ai_messages",
            "subscription_plans",
            "organizations",
            "alembic_version",
        }.issubset(tables)
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine = create_engine(db_url)
        tables_after = set(inspect(engine).get_table_names())
        for table in (
            "roles",
            "users",
            "refresh_tokens",
            "branches",
            "departments",
            "designations",
            "employees",
            "user_branch_scopes",
            "task_sessions",
            "task_recurrence_rules",
            "tasks",
            "task_assignments",
            "task_progress_updates",
            "task_submissions",
            "task_activity_logs",
            "checklist_templates",
            "checklist_template_items",
            "checklist_instances",
            "checklist_instance_items",
            "task_submission_attachments",
            "audit_logs",
            "fms_flow_templates",
            "fms_stage_templates",
            "fms_flow_instances",
            "fms_stage_instances",
            "fms_stage_attachments",
            "notifications",
            "notification_preferences",
            "automation_jobs",
            "automation_job_runs",
            "reminder_delivery_logs",
            "escalation_rules",
            "escalation_events",
            "email_delivery_logs",
            "ai_conversations",
            "ai_messages",
            "organizations",
            "subscription_plans",
        ):
            assert table not in tables_after
        engine.dispose()
    finally:
        get_settings().database_url = original_url


def test_alembic_upgrade_and_downgrade_postgres() -> None:
    from app.core.config import get_settings

    settings = get_settings()
    test_db_url = settings.test_database_url.strip()
    if not test_db_url:
        return

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)

    original_url = settings.database_url
    settings.database_url = test_db_url
    try:
        # Start from clean schema in the dedicated PostgreSQL test database
        from app.models import Base

        prep_engine = create_engine(test_db_url)
        Base.metadata.drop_all(bind=prep_engine)
        prep_engine.dispose()
        command.downgrade(alembic_cfg, "base")

        command.upgrade(alembic_cfg, "head")
        engine = create_engine(test_db_url)
        tables = set(inspect(engine).get_table_names())
        assert {
            "roles",
            "users",
            "refresh_tokens",
            "branches",
            "departments",
            "designations",
            "employees",
            "user_branch_scopes",
            "task_sessions",
            "task_recurrence_rules",
            "tasks",
            "task_assignments",
            "task_progress_updates",
            "task_submissions",
            "task_activity_logs",
            "checklist_templates",
            "checklist_template_items",
            "checklist_instances",
            "checklist_instance_items",
            "task_submission_attachments",
            "audit_logs",
            "fms_flow_templates",
            "fms_stage_templates",
            "fms_flow_instances",
            "fms_stage_instances",
            "fms_stage_attachments",
            "notifications",
            "notification_preferences",
            "automation_jobs",
            "automation_job_runs",
            "reminder_delivery_logs",
            "escalation_rules",
            "escalation_events",
            "email_delivery_logs",
            "ai_conversations",
            "ai_messages",
            "subscription_plans",
            "organizations",
            "alembic_version",
        }.issubset(tables)
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine = create_engine(test_db_url)
        tables_after = set(inspect(engine).get_table_names())
        assert "task_submission_attachments" not in tables_after
        assert "audit_logs" not in tables_after
        assert "fms_flow_instances" not in tables_after
        assert "automation_jobs" not in tables_after
        assert "notifications" not in tables_after
        assert "ai_conversations" not in tables_after
        assert "ai_messages" not in tables_after
        assert "organizations" not in tables_after
        assert "subscription_plans" not in tables_after
        engine.dispose()
    finally:
        settings.database_url = original_url
