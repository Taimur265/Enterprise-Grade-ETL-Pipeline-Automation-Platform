"""
Pipeline and workflow models.
"""
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Text, Float, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
import enum

from app.db.session import Base


class PipelineStatus(str, enum.Enum):
    """Pipeline status enumeration."""
    DRAFT = "draft"
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class Pipeline(Base):
    """Pipeline model representing ETL workflow."""

    __tablename__ = "pipelines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)

    # Configuration
    status = Column(String(50), default=PipelineStatus.DRAFT)
    config = Column(JSONB, default={})  # Pipeline configuration
    dag_definition = Column(JSONB, default={})  # DAG structure

    # Versioning
    version = Column(Integer, default=1)
    is_template = Column(Boolean, default=False)
    parent_id = Column(UUID(as_uuid=True), ForeignKey('pipelines.id'))

    # Settings
    timeout_seconds = Column(Integer, default=3600)
    max_retries = Column(Integer, default=3)
    retry_delay_seconds = Column(Integer, default=60)
    notification_config = Column(JSONB, default={})

    # Metadata
    tags = Column(JSONB, default=[])
    metadata = Column(JSONB, default={})

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_run_at = Column(DateTime)

    # Relationships
    owner = relationship("User", back_populates="pipelines")
    steps = relationship("PipelineStep", back_populates="pipeline", cascade="all, delete-orphan")
    executions = relationship("PipelineExecution", back_populates="pipeline")
    schedules = relationship("Schedule", back_populates="pipeline")
    versions = relationship("PipelineVersion", back_populates="pipeline")

    def __repr__(self):
        return f"<Pipeline {self.name}>"


class StepType(str, enum.Enum):
    """Pipeline step type enumeration."""
    EXTRACTION = "extraction"
    TRANSFORMATION = "transformation"
    LOADING = "loading"
    VALIDATION = "validation"
    NOTIFICATION = "notification"
    CUSTOM = "custom"


class PipelineStep(Base):
    """Individual step within a pipeline."""

    __tablename__ = "pipeline_steps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_id = Column(UUID(as_uuid=True), ForeignKey('pipelines.id'), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)

    # Step configuration
    step_type = Column(String(50), nullable=False)
    step_order = Column(Integer, nullable=False)
    config = Column(JSONB, default={})

    # Execution settings
    timeout_seconds = Column(Integer, default=600)
    retry_count = Column(Integer, default=0)
    continue_on_failure = Column(Boolean, default=False)

    # Dependencies
    depends_on = Column(JSONB, default=[])  # List of step IDs

    # Conditional execution
    condition = Column(Text)  # Expression for conditional execution

    # Status
    is_enabled = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pipeline = relationship("Pipeline", back_populates="steps")

    def __repr__(self):
        return f"<PipelineStep {self.name}>"


class PipelineVersion(Base):
    """Version history for pipelines."""

    __tablename__ = "pipeline_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_id = Column(UUID(as_uuid=True), ForeignKey('pipelines.id'), nullable=False)
    version_number = Column(Integer, nullable=False)

    # Snapshot of pipeline at this version
    config_snapshot = Column(JSONB, nullable=False)
    dag_snapshot = Column(JSONB, nullable=False)

    # Metadata
    commit_message = Column(Text)
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.id'))

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    pipeline = relationship("Pipeline", back_populates="versions")

    def __repr__(self):
        return f"<PipelineVersion {self.pipeline_id}:{self.version_number}>"
