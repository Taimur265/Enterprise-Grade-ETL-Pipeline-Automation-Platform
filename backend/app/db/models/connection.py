"""
Data source and destination connection models.
"""
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
import enum

from app.db.session import Base


class ConnectionType(str, enum.Enum):
    """Connection type enumeration."""
    # Databases
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLSERVER = "sqlserver"
    ORACLE = "oracle"
    SQLITE = "sqlite"
    MONGODB = "mongodb"
    CASSANDRA = "cassandra"
    ELASTICSEARCH = "elasticsearch"
    DYNAMODB = "dynamodb"

    # Cloud Data Warehouses
    SNOWFLAKE = "snowflake"
    BIGQUERY = "bigquery"
    REDSHIFT = "redshift"
    AZURE_SYNAPSE = "azure_synapse"

    # APIs
    REST_API = "rest_api"
    GRAPHQL = "graphql"
    SOAP = "soap"
    WEBHOOK = "webhook"

    # File Storage
    LOCAL_FILE = "local_file"
    S3 = "s3"
    AZURE_BLOB = "azure_blob"
    GCS = "gcs"
    FTP = "ftp"
    SFTP = "sftp"

    # Message Queues
    KAFKA = "kafka"
    RABBITMQ = "rabbitmq"
    SQS = "sqs"

    # Other
    CUSTOM = "custom"


class Connection(Base):
    """Data connection model for sources and destinations."""

    __tablename__ = "connections"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)

    # Connection type and configuration
    connection_type = Column(String(50), nullable=False)
    config = Column(JSONB, default={})  # Non-sensitive configuration
    credentials_encrypted = Column(Text)  # Encrypted credentials

    # Connection settings
    pool_size = Column(Integer, default=5)
    timeout_seconds = Column(Integer, default=30)
    retry_attempts = Column(Integer, default=3)

    # SSL/TLS settings
    use_ssl = Column(Boolean, default=True)
    ssl_config = Column(JSONB, default={})

    # Status
    is_active = Column(Boolean, default=True)
    last_tested_at = Column(DateTime)
    last_test_status = Column(String(50))
    last_test_message = Column(Text)

    # Metadata
    tags = Column(JSONB, default=[])
    metadata = Column(JSONB, default={})

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Connection {self.name}>"


class ConnectionSchema(Base):
    """Cached schema information for connections."""

    __tablename__ = "connection_schemas"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id = Column(UUID(as_uuid=True), ForeignKey('connections.id'), nullable=False)

    # Schema information
    schema_name = Column(String(255))
    table_name = Column(String(255))
    column_info = Column(JSONB)  # Column details

    # Statistics
    row_count = Column(Integer)
    size_bytes = Column(Integer)

    # Timestamps
    discovered_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ConnectionSchema {self.connection_id}:{self.table_name}>"


class ConnectionPool(Base):
    """Connection pool metrics and management."""

    __tablename__ = "connection_pools"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id = Column(UUID(as_uuid=True), ForeignKey('connections.id'), nullable=False)

    # Pool metrics
    active_connections = Column(Integer, default=0)
    idle_connections = Column(Integer, default=0)
    waiting_requests = Column(Integer, default=0)

    # Performance metrics
    avg_wait_time_ms = Column(Integer)
    avg_use_time_ms = Column(Integer)
    total_connections_created = Column(Integer, default=0)
    total_connections_closed = Column(Integer, default=0)

    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ConnectionPool {self.connection_id}>"
