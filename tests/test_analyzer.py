"""
基本的な動作確認テスト。
実行前に .env ファイルに ANTHROPIC_API_KEY を設定してください。
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
from app.main import app
from app.models.analysis import AnalysisResult, Sentiment

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


MOCK_RESULT = AnalysisResult(
    summary="テスト用レポート要約",
    overall_sentiment=Sentiment.BULLISH,
    stocks=[],
    sectors=["テクノロジー"],
    risk_factors=["金利上昇リスク"],
    source_filename=None,
)


@patch("app.api.routes.analyze.analyze_report", new_callable=AsyncMock, return_value=MOCK_RESULT)
def test_analyze_text(mock_analyze):
    response = client.post(
        "/api/v1/analyze/text",
        json={"text": "Appleの業績は好調で、今後も成長が期待される。"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["overall_sentiment"] == "bullish"
    assert data["summary"] == "テスト用レポート要約"


def test_analyze_text_empty():
    response = client.post("/api/v1/analyze/text", json={"text": "   "})
    assert response.status_code == 422


def test_analyze_file_unsupported_type():
    response = client.post(
        "/api/v1/analyze/file",
        files={"file": ("report.docx", b"dummy", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert response.status_code == 415
