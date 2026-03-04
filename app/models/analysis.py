from pydantic import BaseModel, Field


class MarketData(BaseModel):
    symbol: str = "^NDX"
    current_price: float
    open_price: float
    high_price: float
    low_price: float
    prev_close: float
    change: float
    change_pct: float
    volume: int
    ma5: float | None = None
    ma20: float | None = None
    ma50: float | None = None
    recent_closes: list[float] = Field(default_factory=list)
    as_of: str  # ISO datetime string


class Scenario(BaseModel):
    label: str           # "強気", "弱気", "中立"
    probability: int     # 0-100 (%)
    target_range: str    # e.g. "20,000〜20,500"
    conditions: list[str]
    key_risks: list[str]


class ForecastReview(BaseModel):
    summary: str
    confidence_score: int  # 0-100
    matched_points: list[str]
    missed_points: list[str]


class DecisionSupport(BaseModel):
    stance: str  # "押し目買い", "様子見", "利益確定寄り" など
    reasons: list[str]
    next_actions: list[str]
    invalidation_conditions: list[str]


class TechnicalAnalysisResult(BaseModel):
    market_data: MarketData
    current_situation: str
    key_levels: dict[str, list[str]]  # {"support": [...], "resistance": [...]}
    scenarios: list[Scenario]         # 強気/弱気/中立
    forecast_review: ForecastReview
    decision_support: DecisionSupport
    recommended_watch_points: list[str]
    analysis_basis: str
