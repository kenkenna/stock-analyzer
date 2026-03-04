from fastapi import APIRouter, UploadFile, File, HTTPException
from app.models.analysis import TechnicalAnalysisResult, MarketData
from app.services.pdf_extractor import extract_from_pdf
from app.services.claude_analyzer import analyze_nasdaq
from app.services.market_data import fetch_nasdaq100_data
from app.core.config import settings

router = APIRouter(tags=["analyze"])


@router.get("/market/nasdaq100", response_model=MarketData, summary="NASDAQ 100 現在値取得")
async def get_market_data() -> MarketData:
    return await fetch_nasdaq100_data()


@router.post(
    "/analyze/nasdaq",
    response_model=TechnicalAnalysisResult,
    summary="NASDAQ 100 テクニカル分析",
)
async def analyze_nasdaq_endpoint(
    file: UploadFile = File(...),
) -> TechnicalAnalysisResult:
    if file.size and file.size > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"ファイルサイズが上限 ({settings.max_file_size_mb}MB) を超えています",
        )

    filename = file.filename or ""
    content_type = file.content_type or ""

    if not (filename.endswith(".pdf") or content_type == "application/pdf"):
        raise HTTPException(
            status_code=415,
            detail="対応ファイル形式: PDF (.pdf)",
        )

    text, images_b64 = await extract_from_pdf(file)
    market_data = await fetch_nasdaq100_data()
    return await analyze_nasdaq(text, images_b64, market_data)
