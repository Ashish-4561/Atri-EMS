from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    attachments,
    audit_logs,
    auth,
    automation,
    branches,
    checklists,
    dashboard,
    departments,
    designations,
    employees,
    fms,
    health,
    notifications,
    organization_saas,
    reports,
    roles,
    task_sessions,
    tasks,
    users,
    verifications,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(organization_saas.router)
api_router.include_router(roles.router)
api_router.include_router(dashboard.router)
api_router.include_router(branches.router)
api_router.include_router(departments.router)
api_router.include_router(designations.router)
api_router.include_router(employees.router)
api_router.include_router(users.router)
api_router.include_router(task_sessions.router)
api_router.include_router(tasks.router)
api_router.include_router(checklists.router)
api_router.include_router(attachments.router)
api_router.include_router(verifications.router)
api_router.include_router(audit_logs.router)
api_router.include_router(fms.router)
api_router.include_router(reports.router)
api_router.include_router(notifications.router)
api_router.include_router(automation.router)
api_router.include_router(ai.router)
