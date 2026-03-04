import PyPDF2
import io
from fastapi import UploadFile, HTTPException


async def extract_text_from_pdf(file: UploadFile) -> str:
    content = await file.read()
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(pages).strip()
        if not text:
            raise HTTPException(status_code=422, detail="PDFからテキストを抽出できませんでした（スキャン画像PDFは未対応）")
        return text
    except PyPDF2.errors.PdfReadError as e:
        raise HTTPException(status_code=422, detail=f"PDFの読み込みに失敗しました: {e}")


async def extract_text_from_txt(file: UploadFile) -> str:
    content = await file.read()
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("shift-jis", errors="replace")
