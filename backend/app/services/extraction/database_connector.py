"""
Database connector service for SQL and NoSQL databases.
"""
import json
from typing import Any, Dict, List, Optional, Tuple
import structlog

logger = structlog.get_logger()


class DatabaseConnector:
    """Service for connecting to and extracting data from databases."""

    def __init__(self, connection):
        """
        Initialize database connector.

        Args:
            connection: Connection model instance
        """
        self.connection = connection
        self.connection_type = connection.connection_type
        self.config = connection.config

        # Decrypt credentials
        if connection.credentials_encrypted:
            from app.core.security import encryption_service
            self.credentials = json.loads(
                encryption_service.decrypt(connection.credentials_encrypted)
            )
        else:
            self.credentials = {}

    async def test_connection(self) -> Tuple[bool, str]:
        """
        Test database connection.

        Returns:
            Tuple of (success, message)
        """
        try:
            if self.connection_type in ['postgresql', 'mysql', 'sqlserver', 'oracle', 'sqlite']:
                return await self._test_sql_connection()
            elif self.connection_type == 'mongodb':
                return await self._test_mongodb_connection()
            elif self.connection_type == 'elasticsearch':
                return await self._test_elasticsearch_connection()
            elif self.connection_type in ['snowflake', 'bigquery', 'redshift']:
                return await self._test_warehouse_connection()
            else:
                return False, f"Unsupported connection type: {self.connection_type}"

        except Exception as e:
            logger.error("Connection test failed", error=str(e))
            return False, str(e)

    async def _test_sql_connection(self) -> Tuple[bool, str]:
        """Test SQL database connection."""
        from sqlalchemy import create_engine, text

        connection_string = self._get_connection_string()
        engine = create_engine(connection_string, pool_pre_ping=True)

        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, "Connection successful"
        finally:
            engine.dispose()

    async def _test_mongodb_connection(self) -> Tuple[bool, str]:
        """Test MongoDB connection."""
        from pymongo import MongoClient

        uri = self._get_mongodb_uri()
        client = MongoClient(uri, serverSelectionTimeoutMS=5000)

        try:
            client.admin.command('ping')
            return True, "Connection successful"
        finally:
            client.close()

    async def _test_elasticsearch_connection(self) -> Tuple[bool, str]:
        """Test Elasticsearch connection."""
        from elasticsearch import Elasticsearch

        hosts = self.config.get('hosts', ['localhost:9200'])
        es = Elasticsearch(hosts)

        try:
            if es.ping():
                return True, "Connection successful"
            return False, "Ping failed"
        finally:
            es.close()

    async def _test_warehouse_connection(self) -> Tuple[bool, str]:
        """Test data warehouse connection."""
        if self.connection_type == 'snowflake':
            import snowflake.connector
            conn = snowflake.connector.connect(
                user=self.credentials.get('username'),
                password=self.credentials.get('password'),
                account=self.config.get('account'),
                warehouse=self.config.get('warehouse'),
                database=self.config.get('database')
            )
            try:
                conn.cursor().execute("SELECT 1")
                return True, "Connection successful"
            finally:
                conn.close()

        elif self.connection_type == 'bigquery':
            from google.cloud import bigquery
            client = bigquery.Client(project=self.config.get('project_id'))
            query = "SELECT 1"
            client.query(query).result()
            return True, "Connection successful"

        return False, "Warehouse type not supported"

    def _get_connection_string(self) -> str:
        """Build SQL connection string."""
        db_type = self.connection_type
        host = self.config.get('host', 'localhost')
        port = self.config.get('port')
        database = self.config.get('database', '')
        username = self.credentials.get('username', '')
        password = self.credentials.get('password', '')

        if db_type == 'postgresql':
            port = port or 5432
            return f"postgresql://{username}:{password}@{host}:{port}/{database}"
        elif db_type == 'mysql':
            port = port or 3306
            return f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
        elif db_type == 'sqlserver':
            port = port or 1433
            return f"mssql+pyodbc://{username}:{password}@{host}:{port}/{database}?driver=ODBC+Driver+17+for+SQL+Server"
        elif db_type == 'oracle':
            port = port or 1521
            return f"oracle+cx_oracle://{username}:{password}@{host}:{port}/{database}"
        elif db_type == 'sqlite':
            return f"sqlite:///{database}"

        raise ValueError(f"Unsupported database type: {db_type}")

    def _get_mongodb_uri(self) -> str:
        """Build MongoDB connection URI."""
        host = self.config.get('host', 'localhost')
        port = self.config.get('port', 27017)
        database = self.config.get('database', '')
        username = self.credentials.get('username', '')
        password = self.credentials.get('password', '')

        if username and password:
            return f"mongodb://{username}:{password}@{host}:{port}/{database}"
        return f"mongodb://{host}:{port}/{database}"

    async def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute query and return results.

        Args:
            query: SQL query or query document
            params: Query parameters

        Returns:
            List of result records
        """
        if self.connection_type in ['postgresql', 'mysql', 'sqlserver', 'oracle', 'sqlite']:
            return await self._execute_sql_query(query, params)
        elif self.connection_type == 'mongodb':
            return await self._execute_mongodb_query(query, params)
        elif self.connection_type == 'elasticsearch':
            return await self._execute_elasticsearch_query(query, params)
        else:
            raise ValueError(f"Query execution not supported for: {self.connection_type}")

    async def _execute_sql_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute SQL query."""
        from sqlalchemy import create_engine, text
        import pandas as pd

        connection_string = self._get_connection_string()
        engine = create_engine(connection_string)

        try:
            with engine.connect() as conn:
                result = conn.execute(text(query), params or {})
                df = pd.DataFrame(result.fetchall(), columns=result.keys())

            # Convert to records
            records = df.to_dict('records')

            logger.info(
                "SQL query executed",
                rows_returned=len(records),
                database=self.connection_type
            )

            return records

        finally:
            engine.dispose()

    async def _execute_mongodb_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute MongoDB query."""
        from pymongo import MongoClient
        import json

        uri = self._get_mongodb_uri()
        client = MongoClient(uri)

        try:
            db = client[self.config.get('database')]
            collection_name = params.get('collection') if params else None

            if not collection_name:
                raise ValueError("Collection name required for MongoDB queries")

            collection = db[collection_name]

            # Parse query document
            query_doc = json.loads(query) if isinstance(query, str) else query

            # Execute find
            cursor = collection.find(query_doc)

            # Convert to list
            results = []
            for doc in cursor:
                doc['_id'] = str(doc['_id'])  # Convert ObjectId
                results.append(doc)

            logger.info(
                "MongoDB query executed",
                rows_returned=len(results),
                collection=collection_name
            )

            return results

        finally:
            client.close()

    async def _execute_elasticsearch_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute Elasticsearch query."""
        from elasticsearch import Elasticsearch
        import json

        hosts = self.config.get('hosts', ['localhost:9200'])
        es = Elasticsearch(hosts)

        try:
            index = params.get('index') if params else None
            if not index:
                raise ValueError("Index name required for Elasticsearch queries")

            query_doc = json.loads(query) if isinstance(query, str) else query

            response = es.search(index=index, body=query_doc)

            results = [hit['_source'] for hit in response['hits']['hits']]

            logger.info(
                "Elasticsearch query executed",
                rows_returned=len(results),
                index=index
            )

            return results

        finally:
            es.close()

    async def discover_schema(self) -> List[Dict[str, Any]]:
        """
        Discover database schema.

        Returns:
            List of schema information
        """
        if self.connection_type in ['postgresql', 'mysql', 'sqlserver', 'oracle']:
            return await self._discover_sql_schema()
        elif self.connection_type == 'mongodb':
            return await self._discover_mongodb_schema()
        else:
            return []

    async def _discover_sql_schema(self) -> List[Dict[str, Any]]:
        """Discover SQL database schema."""
        from sqlalchemy import create_engine, inspect

        connection_string = self._get_connection_string()
        engine = create_engine(connection_string)

        try:
            inspector = inspect(engine)
            schemas = []

            for table_name in inspector.get_table_names():
                columns = []
                for column in inspector.get_columns(table_name):
                    columns.append({
                        "name": column['name'],
                        "type": str(column['type']),
                        "nullable": column.get('nullable', True),
                        "default": str(column.get('default', ''))
                    })

                # Get primary keys
                pk = inspector.get_pk_constraint(table_name)

                schemas.append({
                    "table_name": table_name,
                    "columns": columns,
                    "primary_key": pk.get('constrained_columns', [])
                })

            return schemas

        finally:
            engine.dispose()

    async def _discover_mongodb_schema(self) -> List[Dict[str, Any]]:
        """Discover MongoDB schema by sampling documents."""
        from pymongo import MongoClient

        uri = self._get_mongodb_uri()
        client = MongoClient(uri)

        try:
            db = client[self.config.get('database')]
            schemas = []

            for collection_name in db.list_collection_names():
                collection = db[collection_name]

                # Sample documents to infer schema
                sample = list(collection.find().limit(100))

                # Infer fields from sample
                fields = {}
                for doc in sample:
                    for key, value in doc.items():
                        if key not in fields:
                            fields[key] = type(value).__name__

                schemas.append({
                    "collection_name": collection_name,
                    "document_count": collection.count_documents({}),
                    "fields": [
                        {"name": k, "type": v}
                        for k, v in fields.items()
                    ]
                })

            return schemas

        finally:
            client.close()
