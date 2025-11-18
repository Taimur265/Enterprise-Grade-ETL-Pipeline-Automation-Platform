"""
Transformation and data quality models.
"""
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Text, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
import enum

from app.db.session import Base


class TransformationType(str, enum.Enum):
    """Transformation type enumeration."""
    # Data Type
    CAST = "cast"
    CONVERT = "convert"

    # String
    TRIM = "trim"
    UPPERCASE = "uppercase"
    LOWERCASE = "lowercase"
    CONCAT = "concat"
    SPLIT = "split"
    REPLACE = "replace"
    REGEX_EXTRACT = "regex_extract"
    REGEX_REPLACE = "regex_replace"

    # Numeric
    ROUND = "round"
    FLOOR = "floor"
    CEIL = "ceil"
    ABS = "abs"
    CALCULATE = "calculate"

    # Date/Time
    DATE_FORMAT = "date_format"
    DATE_PARSE = "date_parse"
    DATE_ADD = "date_add"
    DATE_DIFF = "date_diff"
    TIMEZONE_CONVERT = "timezone_convert"

    # Conditional
    IF_THEN_ELSE = "if_then_else"
    SWITCH = "switch"
    COALESCE = "coalesce"
    NULLIF = "nullif"

    # Aggregation
    SUM = "sum"
    AVG = "avg"
    COUNT = "count"
    MIN = "min"
    MAX = "max"
    GROUP_BY = "group_by"

    # Restructuring
    PIVOT = "pivot"
    UNPIVOT = "unpivot"
    FLATTEN = "flatten"
    NEST = "nest"

    # Join/Merge
    JOIN = "join"
    UNION = "union"
    LOOKUP = "lookup"
    MERGE = "merge"

    # Filtering
    FILTER = "filter"
    DEDUPLICATE = "deduplicate"
    SAMPLE = "sample"

    # Advanced
    CUSTOM_PYTHON = "custom_python"
    CUSTOM_SQL = "custom_sql"
    ML_PREDICT = "ml_predict"

    # Data Quality
    VALIDATE = "validate"
    STANDARDIZE = "standardize"
    ANONYMIZE = "anonymize"
    ENCRYPT = "encrypt"


class TransformationRule(Base):
    """Reusable transformation rule definition."""

    __tablename__ = "transformation_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)

    # Rule configuration
    transformation_type = Column(String(50), nullable=False)
    config = Column(JSONB, default={})

    # Input/Output schema
    input_schema = Column(JSONB, default={})
    output_schema = Column(JSONB, default={})

    # Settings
    is_public = Column(Boolean, default=False)
    is_template = Column(Boolean, default=False)

    # Metadata
    tags = Column(JSONB, default=[])
    usage_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<TransformationRule {self.name}>"


class ValidationRule(Base):
    """Data validation rule definition."""

    __tablename__ = "validation_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)

    # Validation configuration
    rule_type = Column(String(50), nullable=False)  # not_null, unique, range, pattern, custom
    config = Column(JSONB, default={})

    # Severity and handling
    severity = Column(String(50), default="error")  # error, warning, info
    on_failure = Column(String(50), default="reject")  # reject, flag, fix, skip

    # Error message template
    error_message_template = Column(Text)

    # Statistics
    total_checks = Column(Integer, default=0)
    total_failures = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ValidationRule {self.name}>"


class DataQualityProfile(Base):
    """Data quality profile for a dataset or column."""

    __tablename__ = "data_quality_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey('pipeline_executions.id'), nullable=False)
    step_id = Column(UUID(as_uuid=True))

    # Profile target
    dataset_name = Column(String(255))
    column_name = Column(String(255))

    # Basic statistics
    row_count = Column(Integer)
    null_count = Column(Integer)
    null_percentage = Column(Float)
    distinct_count = Column(Integer)
    distinct_percentage = Column(Float)

    # Type-specific statistics
    data_type = Column(String(50))
    min_value = Column(Text)
    max_value = Column(Text)
    mean_value = Column(Float)
    median_value = Column(Float)
    std_dev = Column(Float)

    # String-specific
    min_length = Column(Integer)
    max_length = Column(Integer)
    avg_length = Column(Float)

    # Pattern analysis
    pattern_distribution = Column(JSONB, default={})
    value_distribution = Column(JSONB, default={})

    # Quality scores
    completeness_score = Column(Float)
    uniqueness_score = Column(Float)
    validity_score = Column(Float)
    overall_score = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<DataQualityProfile {self.dataset_name}:{self.column_name}>"


class MappingRule(Base):
    """Field mapping rule between source and target."""

    __tablename__ = "mapping_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_id = Column(UUID(as_uuid=True), ForeignKey('pipelines.id'), nullable=False)
    step_id = Column(UUID(as_uuid=True))

    # Mapping definition
    source_field = Column(String(255), nullable=False)
    target_field = Column(String(255), nullable=False)

    # Transformation
    transformation_expression = Column(Text)
    transformation_type = Column(String(50))

    # Data types
    source_type = Column(String(50))
    target_type = Column(String(50))

    # Settings
    is_key = Column(Boolean, default=False)
    is_required = Column(Boolean, default=False)
    default_value = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<MappingRule {self.source_field} -> {self.target_field}>"
