"""
Pipeline execution and metrics models.
"""
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Text, Float, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
import enum

from app.db.session import Base


class ExecutionStatus(str, enum.Enum):
    """Execution status enumeration."""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"
    PARTIAL = "partial"


class PipelineExecution(Base):
    """Pipeline execution instance."""

    __tablename__ = "pipeline_executions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_id = Column(UUID(as_uuid=True), ForeignKey('pipelines.id'), nullable=False)
    schedule_id = Column(UUID(as_uuid=True), ForeignKey('schedules.id'))
    triggered_by = Column(UUID(as_uuid=True), ForeignKey('users.id'))

    # Execution info
    execution_number = Column(Integer)
    status = Column(String(50), default=ExecutionStatus.PENDING)
    trigger_type = Column(String(50))  # manual, scheduled, event, api

    # Timing
    queued_at = Column(DateTime)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Float)

    # Parameters
    parameters = Column(JSONB, default={})  # Runtime parameters

    # Results
    result = Column(JSONB, default={})
    error_message = Column(Text)
    error_details = Column(JSONB, default={})

    # Metrics
    records_processed = Column(BigInteger, default=0)
    records_succeeded = Column(BigInteger, default=0)
    records_failed = Column(BigInteger, default=0)
    bytes_processed = Column(BigInteger, default=0)

    # Resource usage
    peak_memory_mb = Column(Float)
    avg_cpu_percent = Column(Float)

    # Retry info
    retry_count = Column(Integer, default=0)
    parent_execution_id = Column(UUID(as_uuid=True))  # For retry tracking

    # Progress
    progress_percent = Column(Float, default=0)
    current_step = Column(String(255))

    # Metadata
    metadata = Column(JSONB, default={})

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pipeline = relationship("Pipeline", back_populates="executions")
    step_executions = relationship("StepExecution", back_populates="pipeline_execution", cascade="all, delete-orphan")
    logs = relationship("ExecutionLog", back_populates="execution", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<PipelineExecution {self.id}>"


class StepExecution(Base):
    """Individual step execution within a pipeline run."""

    __tablename__ = "step_executions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)
    step_id = Column(UUID(as_uuid=True), nullable=False)
    step_name = Column(String(255))

    # Status and timing
    status = Column(String(50), default=ExecutionStatus.PENDING)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Float)

    # Results
    result = Column(JSONB, default={})
    error_message = Column(Text)
    error_details = Column(JSONB, default={})

    # Metrics
    input_records = Column(BigInteger, default=0)
    output_records = Column(BigInteger, default=0)
    rejected_records = Column(BigInteger, default=0)
    bytes_read = Column(BigInteger, default=0)
    bytes_written = Column(BigInteger, default=0)

    # Retry info
    retry_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pipeline_execution = relationship("PipelineExecution", back_populates="step_executions")

    def __repr__(self):
        return f"<StepExecution {self.step_name}>"


class ExecutionLog(Base):
    """Log entries for pipeline executions."""

    __tablename__ = "execution_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)
    step_id = Column(UUID(as_uuid=True))

    # Log entry
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    level = Column(String(20), index=True)  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    message = Column(Text)

    # Context
    context = Column(JSONB, default={})

    # Source
    source = Column(String(255))
    line_number = Column(Integer)

    # Relationships
    execution = relationship("PipelineExecution", back_populates="logs")

    def __repr__(self):
        return f"<ExecutionLog {self.level}: {self.message[:50]}>"


class ExecutionMetric(Base):
    """Time-series metrics for executions."""

    __tablename__ = "execution_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)
    step_id = Column(UUID(as_uuid=True))

    # Metric info
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    metric_name = Column(String(100), nullable=False, index=True)
    metric_value = Column(Float, nullable=False)
    metric_unit = Column(String(50))

    # Tags for filtering
    tags = Column(JSONB, default={})

    def __repr__(self):
        return f"<ExecutionMetric {self.metric_name}={self.metric_value}>"


class ExecutionArtifact(Base):
    """Artifacts produced by executions (files, reports, etc.)."""

    __tablename__ = "execution_artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)
    step_id = Column(UUID(as_uuid=True))

    # Artifact info
    name = Column(String(255), nullable=False)
    artifact_type = Column(String(50))  # data, report, log, config

    # Storage
    storage_path = Column(Text)
    storage_type = Column(String(50))  # local, s3, azure, gcs

    # Metadata
    size_bytes = Column(BigInteger)
    mime_type = Column(String(100))
    checksum = Column(String(100))

    # Retention
    expires_at = Column(DateTime)
    is_deleted = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ExecutionArtifact {self.name}>"
