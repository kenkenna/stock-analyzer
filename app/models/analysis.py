from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class Sentiment(str, Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


class StockMention(BaseModel):
    ticker: str = Field(description="株式ティッカーシンボル (例: AAPL, 7203.T)")
    company_name: Optional[str] = Field(None, description="企業名")
    sentiment: Sentiment = Field(description="センチメント")
    confidence: float = Field(ge=0.0, le=1.0, description="確信度 0.0〜1.0")
    key_points: list[str] = Field(default_factory=list, description="根拠となるポイント")


class AnalysisResult(BaseModel):
    summary: str = Field(description="レポート全体の要約")
    overall_sentiment: Sentiment = Field(description="レポート全体のセンチメント")
    stocks: list[StockMention] = Field(default_factory=list, description="言及された銘柄一覧")
    sectors: list[str] = Field(default_factory=list, description="言及されたセクター")
    risk_factors: list[str] = Field(default_factory=list, description="リスク要因")
    source_filename: Optional[str] = None


class AnalysisRequest(BaseModel):
    text: str = Field(description="分析するテキスト")
    filename: Optional[str] = None
