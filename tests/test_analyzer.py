"""
基本的な動作確認テスト。
実行前に .env ファイルに ANTHROPIC_API_KEY を設定してください。
"""
import io
import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
from app.main import app
from app.models.analysis import (
    DecisionSupport,
    ForecastReview,
    MarketData,
    Scenario,
    TechnicalAnalysisResult,
)

client = TestClient(app)

MOCK_MARKET = MarketData(
    current_price=19850.0,
    open_price=19700.0,
    high_price=19920.0,
    low_price=19650.0,
    prev_close=19700.0,
    change=150.0,
    change_pct=0.76,
    volume=0,
    ma5=19800.0,
    ma20=19500.0,
    ma50=19000.0,
    recent_closes=[19000.0, 19200.0, 19500.0, 19700.0, 19850.0],
    as_of=datetime.now(timezone.utc).isoformat(),
)

MOCK_RESULT = TechnicalAnalysisResult(
    market_data=MOCK_MARKET,
    current_situation="NASDAQ 100 は上昇トレンドを維持しており、短期的には強気の展開が続いている。",
    key_levels={"support": ["19,500", "19,000"], "resistance": ["20,000", "20,500"]},
    scenarios=[
        Scenario(
            label="強気",
            probability=40,
            target_range="20,000〜20,500",
            conditions=["20,000 を明確に突破"],
            key_risks=["過熱感による調整"],
        ),
        Scenario(
            label="弱気",
            probability=35,
            target_range="19,000〜19,500",
            conditions=["19,500 を割り込む"],
            key_risks=["下落が加速するリスク"],
        ),
        Scenario(
            label="中立",
            probability=25,
            target_range="19,500〜20,000",
            conditions=["レンジ内での推移"],
            key_risks=["方向感の欠如"],
        ),
    ],
    forecast_review=ForecastReview(
        summary="押し目形成後の反発想定は概ね一致した一方、上値到達速度は想定を下回った。",
        confidence_score=74,
        matched_points=["主要サポート帯での反発", "出来高増加を伴う上昇"],
        missed_points=["20,000の早期突破は未達", "高値圏での持続力を過大評価"],
    ),
    decision_support=DecisionSupport(
        stance="様子見",
        reasons=["上値抵抗帯に接近", "短期モメンタム鈍化"],
        next_actions=["20,000突破時に段階的に買い増し", "19,500割れでリスク縮小"],
        invalidation_conditions=["出来高を伴う20,000明確突破", "19,500終値割れが連続"],
    ),
    recommended_watch_points=["20,000 の節目突破の有無", "出来高の変化"],
    analysis_basis="アップロードされたチャートと当日の値動きを基に分析。",
)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("app.api.routes.analyze.fetch_nasdaq100_data", new_callable=AsyncMock, return_value=MOCK_MARKET)
def test_get_market_data(mock_market):
    response = client.get("/api/v1/market/nasdaq100")
    assert response.status_code == 200
    data = response.json()
    assert data["current_price"] == 19850.0
    assert data["symbol"] == "^NDX"


@patch("app.api.routes.analyze.fetch_nasdaq100_data", new_callable=AsyncMock, return_value=MOCK_MARKET)
@patch("app.api.routes.analyze.analyze_nasdaq", new_callable=AsyncMock, return_value=MOCK_RESULT)
@patch("app.api.routes.analyze.extract_from_pdf", new_callable=AsyncMock, return_value=("テスト分析テキスト", ["base64imagedata"]))
def test_analyze_nasdaq_pdf(mock_extract, mock_analyze, mock_market):
    pdf_bytes = b"%PDF-1.4 dummy pdf content"
    response = client.post(
        "/api/v1/analyze/nasdaq",
        files={"file": ("chart.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()
    assert "current_situation" in data
    assert "scenarios" in data
    assert "forecast_review" in data
    assert "decision_support" in data
    assert len(data["scenarios"]) == 3


def test_analyze_unsupported_type():
    response = client.post(
        "/api/v1/analyze/nasdaq",
        files={"file": ("report.docx", b"dummy", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert response.status_code == 415
