"""
Database loader service for loading data into various databases.
"""
import time
from typing import Any, Dict, List, Optional
import structlog

logger = structlog.get_logger()


class DatabaseLoader:
    """Service for loading data into databases."""

    def __init__(self, connection):
        """
        Initialize database loader.

        Args:
            connection: Connection model instance
        """
        self.connection = connection
        self.connection_type = connection.connection_type

        # Get credentials
        if connection.credentials_encrypted:
            import json
            from app.core.security import encryption_service
            self.credentials = json.loads(
                encryption_service.decrypt(connection.credentials_encrypted)
            )
        else:
            self.credentials = {}

    async def load(
        self,
        data: List[Dict[str, Any]],
        target_table: str,
        mode: str = "append",
        batch_size: int = 1000,
        upsert_keys: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Load data to database table.

        Args:
            data: Data records to load
            target_table: Target table name
            mode: Load mode (append, replace, upsert)
            batch_size: Batch size for bulk inserts
            upsert_keys: Keys for upsert operations

        Returns:
            Load result statistics
        """
        start_time = time.time()

        if self.connection_type in ['postgresql', 'mysql', 'sqlserver', 'oracle', 'sqlite']:
            result = await self._load_sql(data, target_table, mode, batch_size, upsert_keys)
        elif self.connection_type == 'mongodb':
            result = await self._load_mongodb(data, target_table, mode, batch_size, upsert_keys)
        elif self.connection_type in ['snowflake', 'bigquery', 'redshift']:
            result = await self._load_warehouse(data, target_table, mode, batch_size)
        else:
            raise ValueError(f"Unsupported database type: {self.connection_type}")

        result['duration_seconds'] = time.time() - start_time

        logger.info(
            "Database load completed",
            table=target_table,
            records_loaded=result.get('records_loaded', 0),
            duration=result['duration_seconds']
        )

        return result

    async def _load_sql(
        self,
        data: List[Dict],
        target_table: str,
        mode: str,
        batch_size: int,
        upsert_keys: Optional[List[str]]
    ) -> Dict[str, Any]:
        """Load data to SQL database."""
        from sqlalchemy import create_engine, MetaData, Table, text
        import pandas as pd

        connection_string = self._get_connection_string()
        engine = create_engine(connection_string)

        records_loaded = 0
        records_failed = 0

        try:
            df = pd.DataFrame(data)

            if mode == "replace":
                # Drop and recreate table
                df.to_sql(
                    target_table,
                    engine,
                    if_exists='replace',
                    index=False,
                    chunksize=batch_size
                )
                records_loaded = len(data)

            elif mode == "append":
                df.to_sql(
                    target_table,
                    engine,
                    if_exists='append',
                    index=False,
                    chunksize=batch_size
                )
                records_loaded = len(data)

            elif mode == "upsert":
                if not upsert_keys:
                    raise ValueError("Upsert keys required for upsert mode")

                # Perform upsert using database-specific syntax
                if self.connection_type == 'postgresql':
                    records_loaded = await self._upsert_postgresql(
                        engine, df, target_table, upsert_keys
                    )
                else:
                    # Generic upsert using merge
                    records_loaded = await self._generic_upsert(
                        engine, df, target_table, upsert_keys
                    )

        except Exception as e:
            logger.error("SQL load failed", error=str(e))
            records_failed = len(data)
            raise

        finally:
            engine.dispose()

        return {
            "records_loaded": records_loaded,
            "records_failed": records_failed
        }

    async def _upsert_postgresql(
        self,
        engine,
        df,
        target_table: str,
        upsert_keys: List[str]
    ) -> int:
        """PostgreSQL-specific upsert using ON CONFLICT."""
        from sqlalchemy import text

        columns = df.columns.tolist()
        update_cols = [c for c in columns if c not in upsert_keys]

        # Build upsert statement
        insert_cols = ', '.join(columns)
        values_placeholder = ', '.join([f':{c}' for c in columns])
        conflict_cols = ', '.join(upsert_keys)
        update_clause = ', '.join([f'{c} = EXCLUDED.{c}' for c in update_cols])

        sql = f"""
            INSERT INTO {target_table} ({insert_cols})
            VALUES ({values_placeholder})
            ON CONFLICT ({conflict_cols})
            DO UPDATE SET {update_clause}
        """

        records = df.to_dict('records')

        with engine.connect() as conn:
            for record in records:
                conn.execute(text(sql), record)
            conn.commit()

        return len(records)

    async def _generic_upsert(
        self,
        engine,
        df,
        target_table: str,
        upsert_keys: List[str]
    ) -> int:
        """Generic upsert for databases without native support."""
        from sqlalchemy import MetaData, Table

        metadata = MetaData()
        table = Table(target_table, metadata, autoload_with=engine)

        records = df.to_dict('records')
        loaded = 0

        with engine.connect() as conn:
            for record in records:
                # Check if exists
                key_conditions = ' AND '.join([
                    f"{k} = :{k}" for k in upsert_keys
                ])

                exists = conn.execute(
                    text(f"SELECT 1 FROM {target_table} WHERE {key_conditions}"),
                    {k: record[k] for k in upsert_keys}
                ).fetchone()

                if exists:
                    # Update
                    update_cols = [c for c in record.keys() if c not in upsert_keys]
                    set_clause = ', '.join([f"{c} = :{c}" for c in update_cols])
                    conn.execute(
                        text(f"UPDATE {target_table} SET {set_clause} WHERE {key_conditions}"),
                        record
                    )
                else:
                    # Insert
                    cols = ', '.join(record.keys())
                    vals = ', '.join([f':{k}' for k in record.keys()])
                    conn.execute(
                        text(f"INSERT INTO {target_table} ({cols}) VALUES ({vals})"),
                        record
                    )
                loaded += 1

            conn.commit()

        return loaded

    async def _load_mongodb(
        self,
        data: List[Dict],
        target_table: str,
        mode: str,
        batch_size: int,
        upsert_keys: Optional[List[str]]
    ) -> Dict[str, Any]:
        """Load data to MongoDB."""
        from pymongo import MongoClient, UpdateOne

        uri = self._get_mongodb_uri()
        client = MongoClient(uri)

        try:
            db = client[self.connection.config.get('database')]
            collection = db[target_table]

            if mode == "replace":
                collection.drop()
                result = collection.insert_many(data)
                records_loaded = len(result.inserted_ids)

            elif mode == "append":
                result = collection.insert_many(data)
                records_loaded = len(result.inserted_ids)

            elif mode == "upsert":
                if not upsert_keys:
                    raise ValueError("Upsert keys required")

                operations = []
                for record in data:
                    filter_doc = {k: record[k] for k in upsert_keys}
                    operations.append(
                        UpdateOne(filter_doc, {'$set': record}, upsert=True)
                    )

                result = collection.bulk_write(operations)
                records_loaded = result.upserted_count + result.modified_count

            return {"records_loaded": records_loaded, "records_failed": 0}

        finally:
            client.close()

    async def _load_warehouse(
        self,
        data: List[Dict],
        target_table: str,
        mode: str,
        batch_size: int
    ) -> Dict[str, Any]:
        """Load data to cloud data warehouse."""
        import pandas as pd

        df = pd.DataFrame(data)

        if self.connection_type == 'snowflake':
            return await self._load_snowflake(df, target_table, mode)
        elif self.connection_type == 'bigquery':
            return await self._load_bigquery(df, target_table, mode)
        elif self.connection_type == 'redshift':
            return await self._load_redshift(df, target_table, mode)

    async def _load_snowflake(self, df, target_table: str, mode: str) -> Dict[str, Any]:
        """Load data to Snowflake."""
        import snowflake.connector
        from snowflake.connector.pandas_tools import write_pandas

        conn = snowflake.connector.connect(
            user=self.credentials.get('username'),
            password=self.credentials.get('password'),
            account=self.connection.config.get('account'),
            warehouse=self.connection.config.get('warehouse'),
            database=self.connection.config.get('database'),
            schema=self.connection.config.get('schema', 'PUBLIC')
        )

        try:
            success, nchunks, nrows, _ = write_pandas(
                conn, df, target_table.upper(),
                overwrite=(mode == 'replace')
            )
            return {"records_loaded": nrows, "records_failed": 0}
        finally:
            conn.close()

    async def _load_bigquery(self, df, target_table: str, mode: str) -> Dict[str, Any]:
        """Load data to BigQuery."""
        from google.cloud import bigquery

        client = bigquery.Client(project=self.connection.config.get('project_id'))

        job_config = bigquery.LoadJobConfig(
            write_disposition=(
                bigquery.WriteDisposition.WRITE_TRUNCATE if mode == 'replace'
                else bigquery.WriteDisposition.WRITE_APPEND
            )
        )

        table_id = f"{self.connection.config.get('dataset')}.{target_table}"

        job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
        job.result()

        return {"records_loaded": len(df), "records_failed": 0}

    def _get_connection_string(self) -> str:
        """Build SQL connection string."""
        db_type = self.connection_type
        host = self.connection.config.get('host', 'localhost')
        port = self.connection.config.get('port')
        database = self.connection.config.get('database', '')
        username = self.credentials.get('username', '')
        password = self.credentials.get('password', '')

        if db_type == 'postgresql':
            port = port or 5432
            return f"postgresql://{username}:{password}@{host}:{port}/{database}"
        elif db_type == 'mysql':
            port = port or 3306
            return f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
        elif db_type == 'sqlite':
            return f"sqlite:///{database}"

        raise ValueError(f"Unsupported database: {db_type}")

    def _get_mongodb_uri(self) -> str:
        """Build MongoDB URI."""
        host = self.connection.config.get('host', 'localhost')
        port = self.connection.config.get('port', 27017)
        database = self.connection.config.get('database', '')
        username = self.credentials.get('username', '')
        password = self.credentials.get('password', '')

        if username and password:
            return f"mongodb://{username}:{password}@{host}:{port}/{database}"
        return f"mongodb://{host}:{port}/{database}"
