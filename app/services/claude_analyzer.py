import json
import re
import anthropic
from fastapi import HTTPException
from app.core.config import settings
from app.models.analysis import AnalysisResult

_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


SYSTEM_PROMPT = """あなたは株式投資レポートを分析する専門アナリストです。
与えられたレポートを読み、以下を抽出・分析してください。

必ず以下のJSON形式で回答してください（マークダウンのコードブロックは不要です）:
{
  "summary": "レポート全体の日本語要約（200字以内）",
  "overall_sentiment": "bullish" | "bearish" | "neutral",
  "stocks": [
    {
      "ticker": "ティッカーシンボル",
      "company_name": "企業名",
      "sentiment": "bullish" | "bearish" | "neutral",
      "confidence": 0.0〜1.0の数値,
      "key_points": ["根拠1", "根拠2"]
    }
  ],
  "sectors": ["セクター名"],
  "risk_factors": ["リスク要因"]
}

注意:
- 日本株のティッカーは証券コード+.T の形式 (例: 7203.T)
- 米国株は通常のティッカー (例: AAPL)
- 明示的に言及された銘柄のみ含める
- confidence は文脈から判断できる確信度"""


async def analyze_report(text: str, filename: str | None = None) -> AnalysisResult:
    client = get_client()

    # テキストが長すぎる場合は先頭部分のみ使用（Claude の context に収まるよう）
    max_chars = 100_000
    truncated = text[:max_chars]
    if len(text) > max_chars:
        truncated += "\n\n[... テキストが長いため省略されました ...]"

    try:
        message = client.messages.create(
            model=settings.claude_model,
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"以下の投資レポートを分析してください:\n\n{truncated}",
                }
            ],
        )
    except anthropic.AuthenticationError:
        raise HTTPException(status_code=503, detail="APIキーが無効です。.env の ANTHROPIC_API_KEY を確認してください。")
    except anthropic.BadRequestError as e:
        if "credit balance" in str(e):
            raise HTTPException(status_code=503, detail="Anthropic APIのクレジット残高が不足しています。console.anthropic.com で補充してください。")
        raise HTTPException(status_code=503, detail=f"APIリクエストエラー: {e}")
    except anthropic.APIError as e:
        raise HTTPException(status_code=503, detail=f"Anthropic APIエラー: {e}")

    raw = message.content[0].text.strip()

    # JSON 抽出: コードブロック → 裸のオブジェクト の順で試みる
    data = None

    # 1. コードブロック内を探す (```json ... ``` or ``` ... ```)
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if m:
        try:
            data = json.loads(m.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 2. 最初の { から最後の } までを抽出
    if data is None:
        m = re.search(r"\{[\s\S]*\}", raw)
        if m:
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                pass

    if data is None:
        raise HTTPException(status_code=500, detail="AIの応答をパースできませんでした。再度お試しください。")

    result = AnalysisResult(**data)
    result.source_filename = filename
    return result
