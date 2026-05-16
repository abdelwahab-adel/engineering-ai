"""
PDF & file parsing service.
Extracts text from PDFs, images (OCR), and Excel files.
"""
import io
import fitz          # PyMuPDF
import pytesseract
from PIL import Image
import openpyxl
from pathlib import Path
from typing import Optional
import boto3
from botocore.client import Config

from app.core.config import settings


class FileParserService:

    # ── S3 / MinIO ──────────────────────────────────────────────────────────

    def _s3(self):
        kwargs = dict(
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY,
            aws_secret_access_key=settings.AWS_SECRET_KEY,
        )
        if settings.S3_ENDPOINT:
            kwargs["endpoint_url"] = settings.S3_ENDPOINT
            kwargs["config"] = Config(signature_version="s3v4")
        return boto3.client("s3", **kwargs)

    async def upload_file(self, file_bytes: bytes, key: str, content_type: str) -> str:
        s3 = self._s3()
        s3.put_object(
            Bucket=settings.S3_BUCKET,
            Key=key,
            Body=file_bytes,
            ContentType=content_type,
        )
        return f"s3://{settings.S3_BUCKET}/{key}"

    async def download_file(self, key: str) -> bytes:
        s3 = self._s3()
        obj = s3.get_object(Bucket=settings.S3_BUCKET, Key=key)
        return obj["Body"].read()

    # ── Text extraction ──────────────────────────────────────────────────────

    async def extract_pdf(self, file_bytes: bytes) -> dict:
        """Extract text from PDF. Falls back to OCR for scanned pages."""
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        pages_text = []
        total_chars = 0
        scanned_pages = 0

        for page in doc:
            text = page.get_text("text").strip()

            # If a page has very little text, OCR it
            if len(text) < 50:
                scanned_pages += 1
                pix = page.get_pixmap(dpi=200)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                text = pytesseract.image_to_string(img, lang="ara+eng")

            pages_text.append(text)
            total_chars += len(text)

        full_text = "\n\n".join(pages_text)
        return {
            "text": full_text,
            "page_count": len(doc),
            "scanned_pages": scanned_pages,
            "char_count": total_chars,
        }

    async def extract_image(self, file_bytes: bytes) -> str:
        """OCR an image file (PNG, JPG, TIFF)."""
        img = Image.open(io.BytesIO(file_bytes))
        return pytesseract.image_to_string(img, lang="ara+eng")

    async def extract_excel(self, file_bytes: bytes) -> str:
        """Convert Excel to a plain-text table."""
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        lines = []
        for sheet in wb.worksheets:
            lines.append(f"=== {sheet.title} ===")
            for row in sheet.iter_rows(values_only=True):
                cells = [str(c) if c is not None else "" for c in row]
                lines.append("\t".join(cells))
        return "\n".join(lines)

    async def parse(self, file_bytes: bytes, filename: str) -> dict:
        """Auto-detect file type and extract text."""
        ext = Path(filename).suffix.lower()

        if ext == ".pdf":
            result = await self.extract_pdf(file_bytes)
            return result

        if ext in {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
            text = await self.extract_image(file_bytes)
            return {"text": text, "page_count": 1}

        if ext in {".xlsx", ".xls"}:
            text = await self.extract_excel(file_bytes)
            return {"text": text, "page_count": 1}

        if ext in {".txt", ".md"}:
            return {"text": file_bytes.decode("utf-8", errors="replace"), "page_count": 1}

        raise ValueError(f"Unsupported file type: {ext}")


file_parser = FileParserService()
