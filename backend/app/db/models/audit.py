"""
Audit logging and compliance models.
"""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid

from app.db.session import Base


class AuditLog(Base):
    """Audit log for tracking user actions."""

    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'))

    # Action details
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(100), index=True)
    resource_id = Column(UUID(as_uuid=True))

    # Request context
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    request_id = Column(String(100))

    # Changes
    old_values = Column(JSONB)
    new_values = Column(JSONB)

    # Result
    status = Column(String(50))  # success, failure
    error_message = Column(Text)

    # Timestamp
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    user = relationship("User", back_populates="audit_logs")

    def __repr__(self):
        return f"<AuditLog {self.action} by {self.user_id}>"


class DataLineage(Base):
    """Data lineage tracking for compliance and debugging."""

    __tablename__ = "data_lineage"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)

    # Source
    source_type = Column(String(50))  # connection, file, api
    source_id = Column(String(255))
    source_path = Column(Text)

    # Target
    target_type = Column(String(50))
    target_id = Column(String(255))
    target_path = Column(Text)

    # Transformation
    transformation_applied = Column(Text)

    # Records
    records_count = Column(String(50))

    # Timing
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    def __repr__(self):
        return f"<DataLineage {self.source_path} -> {self.target_path}>"


class ComplianceReport(Base):
    """Compliance reports for regulatory requirements."""

    __tablename__ = "compliance_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Report info
    report_type = Column(String(100), nullable=False)  # GDPR, HIPAA, SOC2
    report_name = Column(String(255))

    # Period
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)

    # Content
    report_data = Column(JSONB, default={})
    summary = Column(Text)

    # Status
    status = Column(String(50))  # compliant, non_compliant, partial
    issues_found = Column(String(50))

    # Generated
    generated_by = Column(UUID(as_uuid=True), ForeignKey('users.id'))
    generated_at = Column(DateTime, default=datetime.utcnow)

    # Storage
    file_path = Column(Text)

    def __repr__(self):
        return f"<ComplianceReport {self.report_type}>"


class PIIDetection(Base):
    """Detected PII in data for compliance."""

    __tablename__ = "pii_detections"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)

    # Detection info
    field_name = Column(String(255), nullable=False)
    pii_type = Column(String(100), nullable=False)  # email, phone, ssn, credit_card, etc.
    confidence = Column(String(50))

    # Sample (masked)
    sample_value = Column(Text)

    # Handling
    action_taken = Column(String(50))  # masked, encrypted, removed, flagged

    detected_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<PIIDetection {self.pii_type} in {self.field_name}>"
