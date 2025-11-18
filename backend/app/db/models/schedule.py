"""
Scheduling and trigger models.
"""
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
import enum

from app.db.session import Base


class TriggerType(str, enum.Enum):
    """Trigger type enumeration."""
    CRON = "cron"
    INTERVAL = "interval"
    EVENT = "event"
    FILE_ARRIVAL = "file_arrival"
    DATABASE_CHANGE = "database_change"
    API_WEBHOOK = "api_webhook"
    MANUAL = "manual"
    DEPENDENT = "dependent"


class Schedule(Base):
    """Pipeline schedule definition."""

    __tablename__ = "schedules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_id = Column(UUID(as_uuid=True), ForeignKey('pipelines.id'), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)

    # Trigger configuration
    trigger_type = Column(String(50), nullable=False)
    trigger_config = Column(JSONB, default={})

    # Cron expression (for cron triggers)
    cron_expression = Column(String(100))

    # Timezone
    timezone = Column(String(100), default="UTC")

    # Status
    is_active = Column(Boolean, default=True)

    # Execution window
    start_date = Column(DateTime)
    end_date = Column(DateTime)

    # Blackout periods
    blackout_windows = Column(JSONB, default=[])  # List of blackout periods

    # Concurrency
    max_concurrent_runs = Column(Integer, default=1)
    allow_overlap = Column(Boolean, default=False)

    # Queue settings
    priority = Column(Integer, default=5)  # 1-10, higher is more important
    queue_name = Column(String(100), default="default")

    # Retry settings
    max_retries = Column(Integer, default=3)
    retry_delay_seconds = Column(Integer, default=60)

    # Next run calculation
    next_run_at = Column(DateTime)
    last_run_at = Column(DateTime)

    # Metadata
    tags = Column(JSONB, default=[])

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pipeline = relationship("Pipeline", back_populates="schedules")

    def __repr__(self):
        return f"<Schedule {self.name}>"


class ScheduleHistory(Base):
    """History of schedule runs."""

    __tablename__ = "schedule_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schedule_id = Column(UUID(as_uuid=True), ForeignKey('schedules.id'), nullable=False)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'))

    # Timing
    scheduled_time = Column(DateTime, nullable=False)
    actual_start_time = Column(DateTime)

    # Status
    status = Column(String(50))  # triggered, skipped, missed, completed
    skip_reason = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ScheduleHistory {self.schedule_id}:{self.scheduled_time}>"


class EventTrigger(Base):
    """Event-based trigger configuration."""

    __tablename__ = "event_triggers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schedule_id = Column(UUID(as_uuid=True), ForeignKey('schedules.id'), nullable=False)

    # Event source
    event_source = Column(String(100), nullable=False)  # file, database, api, etc.
    event_type = Column(String(100), nullable=False)

    # Filter conditions
    filter_conditions = Column(JSONB, default={})

    # Debounce settings
    debounce_seconds = Column(Integer, default=0)
    batch_events = Column(Boolean, default=False)
    batch_window_seconds = Column(Integer, default=60)

    # Status
    is_active = Column(Boolean, default=True)
    last_triggered_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<EventTrigger {self.event_source}:{self.event_type}>"


class CalendarEvent(Base):
    """Calendar events for scheduling (holidays, blackouts, etc.)."""

    __tablename__ = "calendar_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text)

    # Event timing
    start_datetime = Column(DateTime, nullable=False)
    end_datetime = Column(DateTime, nullable=False)
    is_all_day = Column(Boolean, default=False)

    # Recurrence
    is_recurring = Column(Boolean, default=False)
    recurrence_rule = Column(String(500))  # RRULE format

    # Event type
    event_type = Column(String(50))  # holiday, maintenance, blackout

    # Scope
    applies_to_all = Column(Boolean, default=False)
    pipeline_ids = Column(JSONB, default=[])

    # Status
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<CalendarEvent {self.name}>"
