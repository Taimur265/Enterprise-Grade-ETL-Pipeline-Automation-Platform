"""
Data extraction endpoints.
"""
from typing import Any, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.api.deps import get_current_user
from app.db.models.user import User
from pydantic import BaseModel

router = APIRouter()


class ExtractionConfig(BaseModel):
    source_type: str  # pdf, excel, csv, api, database
    config: dict


@router.post("/pdf")
async def extract_from_pdf(
    file: UploadFile = File(...),
    use_ocr: bool = Form(False),
    extract_tables: bool = Form(True),
    password: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Extract data from PDF file."""
    from app.services.extraction.pdf_extractor import PDFExtractor

    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")

    content = await file.read()
    extractor = PDFExtractor()

    result = await extractor.extract(
        content,
        use_ocr=use_ocr,
        extract_tables=extract_tables,
        password=password
    )

    return {
        "filename": file.filename,
        "pages": result.get("pages", 0),
        "text": result.get("text", ""),
        "tables": result.get("tables", []),
        "metadata": result.get("metadata", {})
    }


@router.post("/excel")
async def extract_from_excel(
    file: UploadFile = File(...),
    sheet_names: Optional[str] = Form(None),
    header_row: int = Form(0),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Extract data from Excel file."""
    from app.services.extraction.excel_extractor import ExcelExtractor

    if not file.filename.lower().endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="File must be Excel format")

    content = await file.read()
    sheets = sheet_names.split(",") if sheet_names else None

    extractor = ExcelExtractor()
    result = await extractor.extract(
        content,
        sheet_names=sheets,
        header_row=header_row
    )

    return {
        "filename": file.filename,
        "sheets": result
    }


@router.post("/csv")
async def extract_from_csv(
    file: UploadFile = File(...),
    delimiter: str = Form(","),
    encoding: str = Form("utf-8"),
    has_header: bool = Form(True),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Extract data from CSV file."""
    from app.services.extraction.csv_extractor import CSVExtractor

    if not file.filename.lower().endswith('.csv'):
        raise HTTPException(status_code=400, detail="File must be CSV format")

    content = await file.read()
    extractor = CSVExtractor()

    result = await extractor.extract(
        content,
        delimiter=delimiter,
        encoding=encoding,
        has_header=has_header
    )

    return {
        "filename": file.filename,
        "rows": len(result.get("data", [])),
        "columns": result.get("columns", []),
        "data": result.get("data", [])[:100],  # Return first 100 rows
        "dtypes": result.get("dtypes", {})
    }


@router.post("/api")
async def extract_from_api(
    config: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Extract data from API endpoint."""
    from app.services.extraction.api_connector import APIConnector

    connector = APIConnector(config)
    result = await connector.extract()

    return {
        "status": "success",
        "records": len(result.get("data", [])),
        "data": result.get("data", [])
    }


@router.post("/database/query")
async def extract_from_database(
    connection_id: UUID,
    query: str,
    params: Optional[dict] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Extract data from database using query."""
    from app.services.extraction.database_connector import DatabaseConnector
    from app.db.models.connection import Connection
    from sqlalchemy import select

    # Get connection
    result = await db.execute(
        select(Connection).where(Connection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")

    if connection.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    connector = DatabaseConnector(connection)
    data = await connector.execute_query(query, params)

    return {
        "status": "success",
        "records": len(data),
        "data": data
    }


@router.post("/preview")
async def preview_extraction(
    file: UploadFile = File(...),
    rows: int = Form(10),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Preview extracted data from file."""
    filename = file.filename.lower()
    content = await file.read()

    if filename.endswith('.pdf'):
        from app.services.extraction.pdf_extractor import PDFExtractor
        extractor = PDFExtractor()
        result = await extractor.extract(content)
        return {"type": "pdf", "preview": result}

    elif filename.endswith(('.xlsx', '.xls')):
        from app.services.extraction.excel_extractor import ExcelExtractor
        extractor = ExcelExtractor()
        result = await extractor.extract(content)
        # Limit rows
        for sheet in result:
            if "data" in result[sheet]:
                result[sheet]["data"] = result[sheet]["data"][:rows]
        return {"type": "excel", "preview": result}

    elif filename.endswith('.csv'):
        from app.services.extraction.csv_extractor import CSVExtractor
        extractor = CSVExtractor()
        result = await extractor.extract(content)
        result["data"] = result.get("data", [])[:rows]
        return {"type": "csv", "preview": result}

    else:
        raise HTTPException(status_code=400, detail="Unsupported file type")
