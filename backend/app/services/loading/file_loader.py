"""
File loader service for exporting data to various file formats.
"""
import os
import time
from typing import Any, Dict, List, Optional
import structlog

from app.core.config import settings

logger = structlog.get_logger()


class FileLoader:
    """Service for loading data to files."""

    def __init__(self):
        self.output_dir = settings.UPLOAD_DIR

    async def load(
        self,
        data: List[Dict[str, Any]],
        format: str,
        filename: str,
        compression: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Export data to file.

        Args:
            data: Data records to export
            format: Output format (csv, json, parquet, avro)
            filename: Output filename
            compression: Compression type (gzip, snappy, etc.)

        Returns:
            Export result with file path
        """
        import pandas as pd

        os.makedirs(self.output_dir, exist_ok=True)

        df = pd.DataFrame(data)
        file_path = os.path.join(self.output_dir, filename)

        start_time = time.time()

        try:
            if format == "csv":
                compression_type = "gzip" if compression else None
                if compression:
                    file_path += ".gz"
                df.to_csv(file_path, index=False, compression=compression_type)

            elif format == "json":
                compression_type = "gzip" if compression else None
                if compression:
                    file_path += ".gz"
                df.to_json(
                    file_path,
                    orient="records",
                    lines=True,
                    compression=compression_type
                )

            elif format == "parquet":
                compression_type = compression or "snappy"
                file_path += ".parquet"
                df.to_parquet(file_path, compression=compression_type, index=False)

            elif format == "avro":
                file_path += ".avro"
                await self._write_avro(df, file_path)

            elif format == "excel":
                file_path += ".xlsx"
                df.to_excel(file_path, index=False, engine='openpyxl')

            else:
                raise ValueError(f"Unsupported format: {format}")

            file_size = os.path.getsize(file_path)

            logger.info(
                "File export completed",
                format=format,
                records=len(data),
                file_size=file_size
            )

            return {
                "file_path": file_path,
                "file_size": file_size,
                "records": len(data),
                "duration_seconds": time.time() - start_time
            }

        except Exception as e:
            logger.error("File export failed", error=str(e))
            raise

    async def _write_avro(self, df, file_path: str):
        """Write DataFrame to Avro format."""
        import fastavro
        from fastavro.schema import parse_schema

        # Infer Avro schema from DataFrame
        avro_schema = {
            "type": "record",
            "name": "Record",
            "fields": []
        }

        type_mapping = {
            "int64": "long",
            "float64": "double",
            "object": "string",
            "bool": "boolean",
            "datetime64[ns]": "string"
        }

        for col, dtype in df.dtypes.items():
            avro_type = type_mapping.get(str(dtype), "string")
            avro_schema["fields"].append({
                "name": col,
                "type": ["null", avro_type]
            })

        parsed_schema = parse_schema(avro_schema)
        records = df.to_dict('records')

        with open(file_path, 'wb') as f:
            fastavro.writer(f, parsed_schema, records)


class CloudLoader:
    """Service for loading data to cloud storage."""

    def __init__(self, storage_type: str):
        self.storage_type = storage_type

    async def load(
        self,
        data: List[Dict[str, Any]],
        bucket: str,
        path: str,
        format: str = "json"
    ) -> Dict[str, Any]:
        """
        Load data to cloud storage.

        Args:
            data: Data records to upload
            bucket: Storage bucket name
            path: Object path
            format: Output format

        Returns:
            Upload result with location
        """
        import pandas as pd
        import io

        df = pd.DataFrame(data)

        # Serialize data
        if format == "json":
            content = df.to_json(orient="records", lines=True).encode()
            path = f"{path}.json"
        elif format == "csv":
            content = df.to_csv(index=False).encode()
            path = f"{path}.csv"
        elif format == "parquet":
            buffer = io.BytesIO()
            df.to_parquet(buffer, index=False)
            content = buffer.getvalue()
            path = f"{path}.parquet"
        else:
            raise ValueError(f"Unsupported format: {format}")

        # Upload to cloud
        if self.storage_type == "s3":
            location = await self._upload_s3(content, bucket, path)
        elif self.storage_type == "azure":
            location = await self._upload_azure(content, bucket, path)
        elif self.storage_type == "gcs":
            location = await self._upload_gcs(content, bucket, path)
        else:
            raise ValueError(f"Unsupported storage: {self.storage_type}")

        logger.info(
            "Cloud upload completed",
            storage=self.storage_type,
            location=location,
            records=len(data)
        )

        return {
            "location": location,
            "records": len(data),
            "format": format
        }

    async def _upload_s3(self, content: bytes, bucket: str, path: str) -> str:
        """Upload to AWS S3."""
        import boto3

        s3 = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION
        )

        s3.put_object(Bucket=bucket, Key=path, Body=content)

        return f"s3://{bucket}/{path}"

    async def _upload_azure(self, content: bytes, container: str, path: str) -> str:
        """Upload to Azure Blob Storage."""
        from azure.storage.blob import BlobServiceClient

        blob_service = BlobServiceClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING
        )

        blob_client = blob_service.get_blob_client(container, path)
        blob_client.upload_blob(content, overwrite=True)

        return f"azure://{container}/{path}"

    async def _upload_gcs(self, content: bytes, bucket: str, path: str) -> str:
        """Upload to Google Cloud Storage."""
        from google.cloud import storage

        client = storage.Client(project=settings.GCP_PROJECT_ID)
        bucket_obj = client.bucket(bucket)
        blob = bucket_obj.blob(path)
        blob.upload_from_string(content)

        return f"gs://{bucket}/{path}"
