"""
PDF extraction service with OCR and table detection capabilities.
"""
import io
from typing import Any, Dict, List, Optional
import structlog

logger = structlog.get_logger()


class PDFExtractor:
    """Service for extracting data from PDF files."""

    def __init__(self):
        self.supported_formats = ['.pdf']

    async def extract(
        self,
        content: bytes,
        use_ocr: bool = False,
        extract_tables: bool = True,
        password: Optional[str] = None,
        pages: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        Extract text, tables, and metadata from PDF.

        Args:
            content: PDF file content as bytes
            use_ocr: Use OCR for scanned PDFs
            extract_tables: Extract tables from PDF
            password: PDF password if encrypted
            pages: Specific pages to extract (None for all)

        Returns:
            Dictionary containing extracted data
        """
        import pdfplumber
        from PyPDF2 import PdfReader

        result = {
            "pages": 0,
            "text": "",
            "tables": [],
            "metadata": {},
            "form_fields": []
        }

        try:
            # Extract metadata with PyPDF2
            pdf_file = io.BytesIO(content)
            reader = PdfReader(pdf_file)

            if reader.is_encrypted:
                if password:
                    reader.decrypt(password)
                else:
                    raise ValueError("PDF is encrypted. Password required.")

            # Get metadata
            if reader.metadata:
                result["metadata"] = {
                    "title": reader.metadata.get("/Title", ""),
                    "author": reader.metadata.get("/Author", ""),
                    "subject": reader.metadata.get("/Subject", ""),
                    "creator": reader.metadata.get("/Creator", ""),
                    "creation_date": str(reader.metadata.get("/CreationDate", "")),
                    "modification_date": str(reader.metadata.get("/ModificationDate", "")),
                }

            result["pages"] = len(reader.pages)

            # Extract form fields
            if reader.get_form_text_fields():
                result["form_fields"] = [
                    {"name": k, "value": v}
                    for k, v in reader.get_form_text_fields().items()
                ]

            # Extract text and tables with pdfplumber
            pdf_file.seek(0)
            with pdfplumber.open(pdf_file, password=password) as pdf:
                text_parts = []
                tables = []

                page_numbers = pages if pages else range(len(pdf.pages))

                for page_num in page_numbers:
                    if page_num >= len(pdf.pages):
                        continue

                    page = pdf.pages[page_num]

                    # Extract text
                    page_text = page.extract_text() or ""

                    # Use OCR if text extraction failed and OCR is enabled
                    if use_ocr and not page_text.strip():
                        page_text = await self._ocr_page(page)

                    text_parts.append(f"--- Page {page_num + 1} ---\n{page_text}")

                    # Extract tables
                    if extract_tables:
                        page_tables = page.extract_tables()
                        for idx, table in enumerate(page_tables):
                            if table:
                                processed_table = self._process_table(table)
                                tables.append({
                                    "page": page_num + 1,
                                    "table_index": idx,
                                    "headers": processed_table.get("headers", []),
                                    "data": processed_table.get("data", [])
                                })

                result["text"] = "\n\n".join(text_parts)
                result["tables"] = tables

            # Clean text
            result["text"] = self._clean_text(result["text"])

            logger.info(
                "PDF extraction completed",
                pages=result["pages"],
                tables_found=len(result["tables"]),
                text_length=len(result["text"])
            )

        except Exception as e:
            logger.error("PDF extraction failed", error=str(e))
            raise

        return result

    async def _ocr_page(self, page) -> str:
        """
        Perform OCR on a PDF page.

        Args:
            page: pdfplumber page object

        Returns:
            Extracted text from OCR
        """
        try:
            import pytesseract
            from pdf2image import convert_from_bytes

            # Convert page to image
            pil_image = page.to_image(resolution=300).original

            # Perform OCR
            text = pytesseract.image_to_string(pil_image)

            return text
        except Exception as e:
            logger.warning("OCR failed for page", error=str(e))
            return ""

    def _process_table(self, table: List[List]) -> Dict[str, Any]:
        """
        Process raw table data into structured format.

        Args:
            table: Raw table data

        Returns:
            Processed table with headers and data
        """
        if not table:
            return {"headers": [], "data": []}

        # First row as headers
        headers = [str(cell).strip() if cell else f"Column_{i}"
                   for i, cell in enumerate(table[0])]

        # Remaining rows as data
        data = []
        for row in table[1:]:
            row_dict = {}
            for i, cell in enumerate(row):
                header = headers[i] if i < len(headers) else f"Column_{i}"
                row_dict[header] = str(cell).strip() if cell else None
            data.append(row_dict)

        return {"headers": headers, "data": data}

    def _clean_text(self, text: str) -> str:
        """
        Clean extracted text by removing artifacts.

        Args:
            text: Raw extracted text

        Returns:
            Cleaned text
        """
        import re

        # Remove multiple spaces
        text = re.sub(r' +', ' ', text)

        # Remove multiple newlines
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Remove form feed characters
        text = text.replace('\x0c', '')

        # Strip leading/trailing whitespace
        text = text.strip()

        return text

    async def extract_batch(
        self,
        files: List[bytes],
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Extract data from multiple PDF files.

        Args:
            files: List of PDF file contents
            **kwargs: Extraction options

        Returns:
            List of extraction results
        """
        import asyncio

        tasks = [self.extract(content, **kwargs) for content in files]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append({
                    "success": False,
                    "error": str(result),
                    "file_index": i
                })
            else:
                result["success"] = True
                result["file_index"] = i
                processed_results.append(result)

        return processed_results
