from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class FmsFlowCategory(str, Enum):
    REPAIR = "repair"
    HALLMARKING = "hallmarking"
    CUSTOM_ORDER = "custom_order"
    STOCK_TRANSFER = "stock_transfer"
    GENERAL = "general"


class FmsFlowStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ON_HOLD = "on_hold"
    CANCELLED = "cancelled"


class FmsStageStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class FmsFormFieldType(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    DROPDOWN = "dropdown"
    CHECKBOX = "checkbox"
    FILE = "file"


DEFAULT_FMS_TEMPLATES: list[dict[str, object]] = [
    {
        "code": "REPAIR-FLOW",
        "name": "Customer Repair & Alteration Flow",
        "category": FmsFlowCategory.REPAIR.value,
        "description": "End-to-end customer jewellery repair tracking from intake weight verification through karigar work, QC polish, and delivery.",
        "stages": [
            {
                "step_order": 1,
                "name": "Intake, Weight & Damage Inspection",
                "description": "Log incoming ornament weight, stone check, and customer photo proof.",
                "owner_role_code": "employee",
                "sla_hours": 4,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "item_description", "label": "Ornament Description", "field_type": "text", "required": True},
                    {"key": "gross_weight_gm", "label": "Incoming Gross Weight (g)", "field_type": "number", "required": True},
                    {"key": "promised_date", "label": "Promised Delivery Date", "field_type": "date", "required": True},
                ],
            },
            {
                "step_order": 2,
                "name": "Workshop / Karigar Repair Execution",
                "description": "Perform soldering, prong tightening, or sizing and record metal variance.",
                "owner_role_code": "employee",
                "sla_hours": 48,
                "requires_evidence": False,
                "form_fields_json": [
                    {"key": "repair_work_done", "label": "Repair Summary", "field_type": "text", "required": True},
                    {"key": "added_gold_weight_gm", "label": "Added Gold Weight (g)", "field_type": "number", "required": False},
                ],
            },
            {
                "step_order": 3,
                "name": "Ultrasonic Polish & Quality Check",
                "description": "Verify final finish, stone tightness, and final weight before billing.",
                "owner_role_code": "department_manager",
                "sla_hours": 12,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "qc_passed", "label": "Quality & Stone Check Passed", "field_type": "checkbox", "required": True},
                    {"key": "final_weight_gm", "label": "Final Gross Weight (g)", "field_type": "number", "required": True},
                ],
            },
            {
                "step_order": 4,
                "name": "Customer Handoff & Settlement",
                "description": "Deliver ornament to customer and confirm receipt.",
                "owner_role_code": "employee",
                "sla_hours": 24,
                "requires_evidence": False,
                "form_fields_json": [
                    {
                        "key": "handoff_mode",
                        "label": "Delivery Mode",
                        "field_type": "dropdown",
                        "required": True,
                        "options": ["Showroom Pickup", "Insured Courier"],
                    },
                ],
            },
        ],
    },
    {
        "code": "HALLMARK-QC",
        "name": "Hallmarking & Purity Quality Check Flow",
        "category": FmsFlowCategory.HALLMARKING.value,
        "description": "Manage lot assay testing, BIS HUID center dispatch, and showroom counter release.",
        "stages": [
            {
                "step_order": 1,
                "name": "Lot Tagging & Caratmeter Assay",
                "description": "Inspect incoming stock batch and verify purity before hallmark dispatch.",
                "owner_role_code": "department_manager",
                "sla_hours": 6,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "piece_count", "label": "Lot Piece Count", "field_type": "number", "required": True},
                    {
                        "key": "declared_purity",
                        "label": "Assay Purity",
                        "field_type": "dropdown",
                        "required": True,
                        "options": ["22K (916)", "18K (750)", "14K (585)", "24K (999)"],
                    },
                ],
            },
            {
                "step_order": 2,
                "name": "BIS HUID Center Processing",
                "description": "Track lot sent to hallmarking center until laser HUID stamping completes.",
                "owner_role_code": "employee",
                "sla_hours": 48,
                "requires_evidence": False,
                "form_fields_json": [
                    {"key": "huid_batch_ref", "label": "HUID Batch Reference", "field_type": "text", "required": True},
                    {"key": "dispatch_date", "label": "Dispatch Date", "field_type": "date", "required": True},
                ],
            },
            {
                "step_order": 3,
                "name": "HUID Verification & Counter Release",
                "description": "Confirm readable HUID stamps and release pieces to showcase.",
                "owner_role_code": "branch_manager",
                "sla_hours": 12,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "verified_pieces", "label": "Verified Pieces Count", "field_type": "number", "required": True},
                    {"key": "hallmark_verified", "label": "All HUID Marks Verified", "field_type": "checkbox", "required": True},
                ],
            },
        ],
    },
    {
        "code": "BRIDAL-ORDER",
        "name": "Bridal & Custom Order Fulfillment Flow",
        "category": FmsFlowCategory.CUSTOM_ORDER.value,
        "description": "Coordinate bespoke bridal jewellery orders from design lock and CAD approval to finishing and delivery.",
        "stages": [
            {
                "step_order": 1,
                "name": "Design Lock & Booking Terms",
                "description": "Capture design sketch/specifications, purity, and delivery commitment.",
                "owner_role_code": "employee",
                "sla_hours": 8,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "design_spec", "label": "Design & Setting Specification", "field_type": "text", "required": True},
                    {"key": "promised_delivery_date", "label": "Promised Delivery Date", "field_type": "date", "required": True},
                ],
            },
            {
                "step_order": 2,
                "name": "CAD / Wax Prototype Approval",
                "description": "Obtain customer or manager sign-off on CAD render before casting.",
                "owner_role_code": "department_manager",
                "sla_hours": 72,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "design_approved", "label": "Prototype Approved for Production", "field_type": "checkbox", "required": True},
                ],
            },
            {
                "step_order": 3,
                "name": "Manufacturing, Setting & Finishing",
                "description": "Complete casting, kundan/diamond setting, and final weight audit.",
                "owner_role_code": "employee",
                "sla_hours": 120,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "net_weight_gm", "label": "Final Net Weight (g)", "field_type": "number", "required": True},
                    {"key": "stone_weight_ct", "label": "Stone Weight (ct)", "field_type": "number", "required": False},
                ],
            },
            {
                "step_order": 4,
                "name": "Final QC & Bridal Handoff",
                "description": "Final showroom inspection and customer handover sign-off.",
                "owner_role_code": "branch_manager",
                "sla_hours": 24,
                "requires_evidence": False,
                "form_fields_json": [
                    {
                        "key": "handoff_outcome",
                        "label": "Handover Outcome",
                        "field_type": "dropdown",
                        "required": True,
                        "options": ["Delivered to Customer", "Minor Alteration Requested"],
                    },
                ],
            },
        ],
    },
    {
        "code": "STOCK-TRANSFER",
        "name": "Inter-Branch Stock Transfer & Vendor Inward Flow",
        "category": FmsFlowCategory.STOCK_TRANSFER.value,
        "description": "Audit-tracked stock movement between showrooms/head office with tamper-seal proof and destination reconciliation.",
        "stages": [
            {
                "step_order": 1,
                "name": "Stock Packing, Seal & Voucher Prep",
                "description": "Verify voucher line items, seal box with tamper-evident tag, and capture photo.",
                "owner_role_code": "branch_manager",
                "sla_hours": 6,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "voucher_number", "label": "Stock Voucher #", "field_type": "text", "required": True},
                    {"key": "total_packets", "label": "Total Sealed Packets", "field_type": "number", "required": True},
                    {"key": "destination_branch", "label": "Destination Location", "field_type": "text", "required": True},
                ],
            },
            {
                "step_order": 2,
                "name": "Insured Transit Dispatch",
                "description": "Hand over sealed stock to authorized carrier or vault escort.",
                "owner_role_code": "employee",
                "sla_hours": 24,
                "requires_evidence": False,
                "form_fields_json": [
                    {"key": "seal_number", "label": "Tamper Seal #", "field_type": "text", "required": True},
                    {"key": "dispatch_date", "label": "Dispatch Date", "field_type": "date", "required": True},
                ],
            },
            {
                "step_order": 3,
                "name": "Destination Weight Reconciliation & GRN",
                "description": "Verify intact seal, weigh all items, and post Goods Receipt Note.",
                "owner_role_code": "branch_manager",
                "sla_hours": 12,
                "requires_evidence": True,
                "form_fields_json": [
                    {"key": "received_packets", "label": "Received Packets Count", "field_type": "number", "required": True},
                    {"key": "reconciled_ok", "label": "Weights & Seals Reconciled", "field_type": "checkbox", "required": True},
                ],
            },
        ],
    },
]


class FmsFlowTemplate(TimestampMixin, Base):
    """Reusable Flow Management System workflow blueprint."""

    __tablename__ = "fms_flow_templates"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_fms_templates_org_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    category: Mapped[str] = mapped_column(
        String(60),
        index=True,
        nullable=False,
        default=FmsFlowCategory.GENERAL.value,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    branch = relationship("Branch", lazy="joined")
    stages: Mapped[list["FmsStageTemplate"]] = relationship(
        "FmsStageTemplate",
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="FmsStageTemplate.step_order.asc()",
        lazy="selectin",
    )


class FmsStageTemplate(TimestampMixin, Base):
    """Sequential stage blueprint and configurable form fields within an FMS flow template."""

    __tablename__ = "fms_stage_templates"
    __table_args__ = (
        UniqueConstraint("template_id", "step_order", name="uq_fms_stage_template_order"),
        CheckConstraint("step_order >= 1", name="ck_fms_stage_tmpl_step_pos"),
        CheckConstraint("sla_hours >= 1", name="ck_fms_stage_tmpl_sla_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fms_flow_templates.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_role_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    sla_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    requires_evidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    form_fields_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    template = relationship("FmsFlowTemplate", back_populates="stages")
    department = relationship("Department", lazy="joined")


class FmsFlowInstance(TimestampMixin, Base):
    """Active or completed operational flow run across branches/departments."""

    __tablename__ = "fms_flow_instances"
    __table_args__ = (
        UniqueConstraint("organization_id", "flow_number", name="uq_fms_flows_org_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    flow_number: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fms_flow_templates.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(220), index=True, nullable=False)
    reference_code: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    customer_or_vendor: Mapped[str | None] = mapped_column(String(150), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    current_stage_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30),
        index=True,
        nullable=False,
        default=FmsFlowStatus.IN_PROGRESS.value,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    template = relationship("FmsFlowTemplate", lazy="joined")
    branch = relationship("Branch", lazy="joined")
    department = relationship("Department", lazy="joined")
    stages: Mapped[list["FmsStageInstance"]] = relationship(
        "FmsStageInstance",
        back_populates="flow_instance",
        cascade="all, delete-orphan",
        order_by="FmsStageInstance.step_order.asc()",
        lazy="selectin",
    )
    attachments: Mapped[list["FmsStageAttachment"]] = relationship(
        "FmsStageAttachment",
        back_populates="flow_instance",
        cascade="all, delete-orphan",
        order_by="FmsStageAttachment.created_at.desc()",
        lazy="selectin",
    )


class FmsStageInstance(TimestampMixin, Base):
    """Execution record, SLA deadline, and form values for an individual FMS stage."""

    __tablename__ = "fms_stage_instances"
    __table_args__ = (
        UniqueConstraint("flow_instance_id", "step_order", name="uq_fms_stage_instance_order"),
        CheckConstraint("step_order >= 1", name="ck_fms_stage_inst_step_pos"),
        CheckConstraint("sla_hours >= 1", name="ck_fms_stage_inst_sla_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    flow_instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fms_flow_instances.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage_template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fms_stage_templates.id", ondelete="SET NULL"),
        nullable=True,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_role_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sla_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30),
        index=True,
        nullable=False,
        default=FmsStageStatus.PENDING.value,
    )
    requires_evidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    form_schema_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    form_data_json: Mapped[dict[str, object]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    handoff_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    flow_instance = relationship("FmsFlowInstance", back_populates="stages")
    department = relationship("Department", lazy="joined")
    assigned_employee = relationship("Employee", lazy="joined")
    completed_by_user = relationship("User", foreign_keys=[completed_by_user_id], lazy="joined")
    attachments: Mapped[list["FmsStageAttachment"]] = relationship(
        "FmsStageAttachment",
        back_populates="stage_instance",
        cascade="all, delete-orphan",
        order_by="FmsStageAttachment.created_at.desc()",
        lazy="selectin",
    )


class FmsStageAttachment(Base):
    """Evidence file securely attached to an FMS stage."""

    __tablename__ = "fms_stage_attachments"
    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="ck_fms_att_file_size_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    flow_instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fms_flow_instances.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage_instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fms_stage_instances.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(30), nullable=False, default="local")
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    flow_instance = relationship("FmsFlowInstance", back_populates="attachments")
    stage_instance = relationship("FmsStageInstance", back_populates="attachments")
    uploaded_by_user = relationship("User", foreign_keys=[uploaded_by_user_id], lazy="joined")
