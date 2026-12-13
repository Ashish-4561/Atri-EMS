from __future__ import annotations

import csv
import io
from datetime import date
import uuid

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.models.task import TaskPriority, TaskStatus
from app.models.user import User
from app.schemas.reports import ReportDatePreset, ReportExportFormat, ReportType, ScopeMetaOut
from app.services import audit_service, report_service

_MAX_EXPORT_ROWS = 5000


def _csv_safe(val: object) -> str:
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@"):
        return f"'{s}"
    return s


def _latin_safe(val: object) -> str:
    if val is None:
        return ""
    return str(val).encode("latin-1", "replace").decode("latin-1")


def _extract_report_table(
    db: Session,
    actor: User,
    *,
    report_type: ReportType,
    preset: ReportDatePreset,
    date_from: date | None,
    date_to: date | None,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
    employee_id: uuid.UUID | None,
    priority: TaskPriority | None,
    status: TaskStatus | None,
) -> tuple[str, ScopeMetaOut, list[str], list[list[object]]]:
    """Fetch scoped MIS report data and normalize it into title, metadata, headers, and rows."""
    if report_type == ReportType.OVERVIEW:
        rep = report_service.get_mis_overview_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            department_id=department_id,
        )
        headers = ["Metric", "Value"]
        rows: list[list[object]] = [
            ["Total Branches", rep.total_branches],
            ["Total Active Employees", rep.total_active_employees],
            ["Total Tasks", rep.total_tasks],
            ["Pending Tasks", rep.pending_tasks],
            ["In-Progress Tasks", rep.in_progress_tasks],
            ["Submitted Tasks", rep.submitted_tasks],
            ["Approved Tasks", rep.approved_tasks],
            ["Rejected Tasks", rep.rejected_tasks],
            ["Overdue Tasks", rep.overdue_tasks],
            ["Delegated Tasks", rep.delegated_tasks],
            ["Checklist Completion Rate (%)", rep.checklist_completion_rate],
            ["Active FMS Flows", rep.active_fms_flows],
            ["Completed FMS Flows", rep.completed_fms_flows],
            ["Overdue FMS Stages", rep.overdue_fms_stages],
        ]
        return "MIS Management Overview", rep.meta, headers, rows

    if report_type == ReportType.TASKS:
        rep = report_service.get_task_performance_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=employee_id,
            priority=priority,
            status=status,
            page=1,
            page_size=_MAX_EXPORT_ROWS,
        )
        headers = [
            "Task Code",
            "Title",
            "Branch",
            "Department",
            "Assigned Employee",
            "Priority",
            "Status",
            "Due Date",
            "Delegated",
            "Overdue",
            "Rejections",
            "Completion Hrs",
            "Verification Hrs",
        ]
        rows = [
            [
                r.task_code,
                r.title,
                r.branch_name,
                r.department_name or "-",
                r.assigned_employee_name or "Unassigned",
                r.priority,
                r.status,
                r.due_date.isoformat(),
                "Yes" if r.is_delegated else "No",
                "Yes" if r.is_overdue else "No",
                r.rejection_count,
                r.completion_hours if r.completion_hours is not None else "-",
                r.verification_hours if r.verification_hours is not None else "-",
            ]
            for r in rep.items
        ]
        return "Task Performance Report", rep.meta, headers, rows

    if report_type == ReportType.EMPLOYEES:
        rep = report_service.get_employee_performance_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=employee_id,
            page=1,
            page_size=_MAX_EXPORT_ROWS,
        )
        headers = [
            "Employee Code",
            "Employee Name",
            "Branch",
            "Department",
            "Assigned",
            "Completed",
            "Approved",
            "Rejected",
            "Pending",
            "Overdue",
            "Completion %",
            "Avg Completion Hrs",
        ]
        rows = [
            [
                r.employee_code,
                r.employee_name,
                r.branch_name,
                r.department_name or "-",
                r.assigned_tasks,
                r.completed_tasks,
                r.approved_tasks,
                r.rejected_tasks,
                r.pending_tasks,
                r.overdue_tasks,
                r.completion_percentage,
                r.avg_completion_hours if r.avg_completion_hours is not None else "-",
            ]
            for r in rep.items
        ]
        return "Employee Performance Report", rep.meta, headers, rows

    if report_type == ReportType.BRANCHES:
        rep = report_service.get_branch_performance_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            page=1,
            page_size=_MAX_EXPORT_ROWS,
        )
        headers = [
            "Branch Code",
            "Branch Name",
            "Employees",
            "Assigned Tasks",
            "Completed Tasks",
            "Pending Tasks",
            "Overdue Tasks",
            "Checklist Rate %",
            "Active FMS",
            "Completed FMS",
        ]
        rows = [
            [
                r.branch_code,
                r.branch_name,
                r.total_employees,
                r.total_assigned_tasks,
                r.completed_tasks,
                r.pending_tasks,
                r.overdue_tasks,
                r.checklist_completion_rate,
                r.active_fms_flows,
                r.completed_fms_flows,
            ]
            for r in rep.items
        ]
        return "Branch Performance Comparison Report", rep.meta, headers, rows

    if report_type == ReportType.DEPARTMENTS:
        rep = report_service.get_department_performance_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            department_id=department_id,
            page=1,
            page_size=_MAX_EXPORT_ROWS,
        )
        headers = [
            "Dept Code",
            "Department Name",
            "Employees",
            "Assigned",
            "Completed",
            "Approved",
            "Rejected",
            "Pending",
            "Overdue",
            "Avg Completion Hrs",
        ]
        rows = [
            [
                r.department_code,
                r.department_name,
                r.employee_count,
                r.assigned_tasks,
                r.completed_tasks,
                r.approved_tasks,
                r.rejected_tasks,
                r.pending_tasks,
                r.overdue_tasks,
                r.avg_completion_hours if r.avg_completion_hours is not None else "-",
            ]
            for r in rep.items
        ]
        return "Department Performance Report", rep.meta, headers, rows

    if report_type == ReportType.CHECKLISTS:
        rep = report_service.get_checklist_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=employee_id,
            page=1,
            page_size=_MAX_EXPORT_ROWS,
        )
        headers = [
            "Date",
            "Template Code",
            "Checklist Title",
            "Branch",
            "Department",
            "Assigned Employee",
            "Status",
            "Completed / Total",
            "Completion %",
            "Missed",
        ]
        rows = [
            [
                r.scheduled_date.isoformat(),
                r.template_code,
                r.template_title,
                r.branch_name,
                r.department_name or "-",
                r.assigned_employee_name or "Unassigned",
                r.status,
                f"{r.completed_items}/{r.total_items}",
                r.completion_rate,
                "Yes" if r.is_missed else "No",
            ]
            for r in rep.items
        ]
        return "Daily Checklist Execution Report", rep.meta, headers, rows

    if report_type == ReportType.VERIFICATION:
        rep = report_service.get_verification_report(
            db,
            actor,
            preset=preset,
            date_from=date_from,
            date_to=date_to,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=employee_id,
            page=1,
            page_size=_MAX_EXPORT_ROWS,
        )
        headers = [
            "Task Code",
            "Task Title",
            "Submission #",
            "Branch",
            "Department",
            "Employee",
            "Reviewer",
            "Decision",
            "Submitted At",
            "Reviewed At",
            "Verification Hrs",
        ]
        rows = [
            [
                r.task_code,
                r.task_title,
                r.submission_number,
                r.branch_name,
                r.department_name or "-",
                r.employee_name or "-",
                r.reviewer_name or "Pending",
                r.review_status,
                r.submitted_at.strftime("%Y-%m-%d %H:%M"),
                r.reviewed_at.strftime("%Y-%m-%d %H:%M") if r.reviewed_at else "-",
                r.verification_hours if r.verification_hours is not None else "-",
            ]
            for r in rep.items
        ]
        return "Verification Activity Report", rep.meta, headers, rows

    # FMS
    rep = report_service.get_fms_report(
        db,
        actor,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        page=1,
        page_size=_MAX_EXPORT_ROWS,
    )
    headers = [
        "Flow #",
        "Title",
        "Template",
        "Category",
        "Branch",
        "Department",
        "Status",
        "Stage Progress",
        "Overdue Stage",
        "Started At",
        "Completion Hrs",
    ]
    rows = [
        [
            r.flow_number,
            r.title,
            r.template_name,
            r.category,
            r.branch_name,
            r.department_name or "-",
            r.status,
            f"{r.completed_stages}/{r.total_stages}",
            "Yes" if r.has_overdue_stage else "No",
            r.started_at.strftime("%Y-%m-%d %H:%M"),
            r.completion_hours if r.completion_hours is not None else "-",
        ]
        for r in rep.items
    ]
    return "FMS Workflows Report", rep.meta, headers, rows


def _format_meta_lines(title: str, meta: ScopeMetaOut) -> list[tuple[str, str]]:
    date_label = (
        f"{meta.date_from.isoformat()} to {meta.date_to.isoformat()}"
        if meta.date_from and meta.date_to
        else "All Dates"
    )
    return [
        ("Report Title", title),
        ("Date Range", f"{date_label} ({meta.preset.value})"),
        ("Branch Scope", meta.branch_name or "All Permitted Branches"),
        ("Department Scope", meta.department_name or "All Permitted Departments"),
        ("Generated At (UTC)", meta.generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")),
    ]


def _render_csv(title: str, meta: ScopeMetaOut, headers: list[str], rows: list[list[object]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    for k, v in _format_meta_lines(title, meta):
        writer.writerow([k, _csv_safe(v)])
    writer.writerow([])
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_csv_safe(cell) for cell in row])
    return buf.getvalue().encode("utf-8-sig")


def _render_xlsx(title: str, meta: ScopeMetaOut, headers: list[str], rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "MIS Report"

    title_font = Font(name="Calibri", size=14, bold=True, color="252B28")
    meta_label_font = Font(name="Calibri", size=10, bold=True, color="477A65")
    header_fill = PatternFill(start_color="477A65", end_color="477A65", fill_type="solid")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")

    ws.cell(row=1, column=1, value="Atri EMS – Operational MIS Report").font = title_font
    row_idx = 2
    for k, v in _format_meta_lines(title, meta):
        c1 = ws.cell(row=row_idx, column=1, value=k)
        c1.font = meta_label_font
        ws.cell(row=row_idx, column=2, value=str(v))
        row_idx += 1

    row_idx += 1
    header_row = row_idx
    for col_idx, heading in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=heading)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for data_offset, data_row in enumerate(rows, start=1):
        r_num = header_row + data_offset
        for col_idx, val in enumerate(data_row, start=1):
            ws.cell(row=r_num, column=col_idx, value=val)

    ws.freeze_panes = f"A{header_row + 1}"
    for col_idx in range(1, len(headers) + 1):
        col_letter = get_column_letter(col_idx)
        max_len = max(
            [len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(header_row, header_row + len(rows) + 1)]
            + [len(headers[col_idx - 1]), 12]
        )
        ws.column_dimensions[col_letter].width = min(max_len + 4, 42)

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _render_pdf(title: str, meta: ScopeMetaOut, headers: list[str], rows: list[list[object]]) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(37, 43, 40)
    pdf.cell(
        0,
        8,
        _latin_safe("Atri EMS - Operational MIS Report"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(80, 88, 84)
    for k, v in _format_meta_lines(title, meta):
        pdf.cell(0, 5, _latin_safe(f"{k}: {v}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    usable_width = pdf.w - pdf.l_margin - pdf.r_margin
    col_w = usable_width / max(1, len(headers))

    def _draw_header():
        pdf.set_fill_color(71, 122, 101)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 7.5)
        for h in headers:
            pdf.cell(col_w, 7, _latin_safe(h)[:22], border=1, fill=True)
        pdf.ln()

    _draw_header()
    pdf.set_font("Helvetica", "", 7.5)
    pdf.set_text_color(37, 43, 40)

    if not rows:
        pdf.cell(usable_width, 8, "No records matched the selected report filters.", border=1, ln=True)
    else:
        for idx, row in enumerate(rows):
            if pdf.get_y() > pdf.h - 20:
                pdf.add_page()
                _draw_header()
                pdf.set_font("Helvetica", "", 7.5)
                pdf.set_text_color(37, 43, 40)
            if idx % 2 == 1:
                pdf.set_fill_color(247, 248, 246)
            else:
                pdf.set_fill_color(255, 255, 255)
            for cell in row:
                pdf.cell(col_w, 6.5, _latin_safe(cell)[:24], border=1, fill=True)
            pdf.ln()

    return bytes(pdf.output())


def export_report_file(
    db: Session,
    actor: User,
    *,
    report_type: ReportType,
    export_format: ReportExportFormat,
    preset: ReportDatePreset = ReportDatePreset.THIS_MONTH,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    priority: TaskPriority | None = None,
    status: TaskStatus | None = None,
) -> tuple[bytes, str, str]:
    title, meta, headers, rows = _extract_report_table(
        db,
        actor,
        report_type=report_type,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        priority=priority,
        status=status,
    )

    if export_format == ReportExportFormat.CSV:
        payload_bytes = _render_csv(title, meta, headers, rows)
        media_type = "text/csv; charset=utf-8"
        ext = "csv"
    elif export_format == ReportExportFormat.XLSX:
        payload_bytes = _render_xlsx(title, meta, headers, rows)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    else:
        payload_bytes = _render_pdf(title, meta, headers, rows)
        media_type = "application/pdf"
        ext = "pdf"

    filename = f"atri_ems_{report_type.value}_report_{date.today().isoformat()}.{ext}"
    audit_service.record_audit(
        db,
        event_type="report.exported",
        entity_type="mis_report",
        actor=actor,
        branch_id=branch_id,
        department_id=department_id,
        description=f"Exported {title} as {ext.upper()} ({len(rows)} rows)",
        changes={
            "report_type": report_type.value,
            "format": ext,
            "preset": preset.value,
            "row_count": len(rows),
        },
    )
    db.commit()
    return payload_bytes, media_type, filename
