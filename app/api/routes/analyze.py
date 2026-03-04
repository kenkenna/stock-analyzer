from fastapi import APIRouter, UploadFile, File, HTTPException
from app.models.analysis import AnalysisResult, AnalysisRequest
from app.services.pdf_extractor import extract_text_from_pdf, extract_text_from_txt
from app.services.claude_analyzer import analyze_report
from app.core.config import settings

router = APIRouter(prefix="/analyze", tags=["analyze"])

ALLOWED_TYPES = {
    "application/pdf": extract_text_from_pdf,
    "text/plain": extract_text_from_txt,
    # ブラウザによっては Content-Type が異なる場合がある
    "application/octet-stream": None,
}


@router.post("/file", response_model=AnalysisResult, summary="ファイルをアップロードして分析")
async def analyze_file(file: UploadFile = File(...)) -> AnalysisResult:
    if file.size and file.size > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"ファイルサイズが上限 ({settings.max_file_size_mb}MB) を超えています",
        )

    filename = file.filename or ""
    content_type = file.content_type or ""

    if filename.endswith(".pdf") or content_type == "application/pdf":
        text = await extract_text_from_pdf(file)
    elif filename.endswith(".txt") or content_type == "text/plain":
        text = await extract_text_from_txt(file)
    else:
        raise HTTPException(
            status_code=415,
            detail="対応ファイル形式: PDF (.pdf), テキスト (.txt)",
        )

    return await analyze_report(text, filename=filename)


@router.post("/text", response_model=AnalysisResult, summary="テキストを直接送信して分析")
async def analyze_text(request: AnalysisRequest) -> AnalysisResult:
    if not request.text.strip():
        raise HTTPException(status_code=422, detail="テキストが空です")
    return await analyze_report(request.text, filename=request.filename)
