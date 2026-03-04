import json
import re
import anthropic
from fastapi import HTTPException
from app.core.config import settings
from app.models.analysis import MarketData, TechnicalAnalysisResult

_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


SYSTEM_PROMPT = """あなたはプロのテクニカルアナリストです。
ユーザーが提供した「週末時点の NASDAQ 100 テクニカル分析（予想）」と、当日の実際の値動きデータを照合してください。
照合結果を踏まえて、今後の値動きシナリオと意思決定支援を提示してください。

必ず以下の JSON 形式のみで回答してください（マークダウンのコードブロック・説明文は不要）:
{
  "current_situation": "現在の相場状況の簡潔なサマリー（200字以内）",
  "key_levels": {
    "support": ["サポートレベル1（例: 19,500）", "サポートレベル2"],
    "resistance": ["レジスタンスレベル1（例: 20,000）", "レジスタンスレベル2"]
  },
  "scenarios": [
    {
      "label": "強気",
      "probability": 40,
      "target_range": "20,000〜20,500",
      "conditions": ["条件1", "条件2"],
      "key_risks": ["このシナリオのリスク"]
    },
    {
      "label": "弱気",
      "probability": 35,
      "target_range": "19,000〜19,500",
      "conditions": ["条件1", "条件2"],
      "key_risks": ["このシナリオのリスク"]
    },
    {
      "label": "中立",
      "probability": 25,
      "target_range": "19,500〜20,000",
      "conditions": ["条件1", "条件2"],
      "key_risks": ["このシナリオのリスク"]
    }
  ],
  "forecast_review": {
    "summary": "週末分析の予測と実績値動きの整合性サマリー（200字以内）",
    "confidence_score": 72,
    "matched_points": ["当たった予測1", "当たった予測2"],
    "missed_points": ["外れた予測1", "想定不足1"]
  },
  "decision_support": {
    "stance": "現在の推奨スタンス（例: 押し目買い / 様子見 / 利益確定寄り）",
    "reasons": ["推奨理由1", "推奨理由2"],
    "next_actions": ["具体的な次の行動1", "具体的な次の行動2"],
    "invalidation_conditions": ["この判断を取り消す条件1", "条件2"]
  },
  "recommended_watch_points": ["注目すべきポイント1", "注目すべきポイント2", "注目すべきポイント3"],
  "analysis_basis": "今回の分析の根拠・注意点（チャートデータの質や制限事項など）"
}

注意:
- scenarios の probability の合計は必ず 100 になること
- confidence_score は 0-100 の整数で出力すること
- すべての数値・分析は提供されたデータに基づくこと
- 投機的な断定は避け、確率と条件で表現すること"""


def _build_content(text: str, images_b64: list[str], market_data: MarketData) -> list:
    """Claude API に渡す content リストを構築する。"""
    market_summary = f"""【本日の NASDAQ 100 実際の値動き】
現在値: {market_data.current_price:,.2f}
始値: {market_data.open_price:,.2f}  高値: {market_data.high_price:,.2f}  安値: {market_data.low_price:,.2f}
前日比: {market_data.change:+,.2f} ({market_data.change_pct:+.2f}%)
前日終値: {market_data.prev_close:,.2f}
MA5: {market_data.ma5 or 'N/A'}  MA20: {market_data.ma20 or 'N/A'}  MA50: {market_data.ma50 or 'N/A'}
直近30日終値: {', '.join(str(c) for c in market_data.recent_closes[-10:])} (最新10日分)
データ取得時刻: {market_data.as_of}"""

    content: list = [{"type": "text", "text": market_summary}]

    if text.strip():
        content.append({
            "type": "text",
            "text": f"\n【アップロードされた週末分析テキスト（予想）】\n{text[:80_000]}"
        })

    for i, img_b64 in enumerate(images_b64):
        content.append({"type": "text", "text": f"\n【チャート画像 {i + 1} ページ目】"})
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": img_b64,
            },
        })

    content.append({
        "type": "text",
        "text": (
            "\n上記のデータを総合的に分析し、"
            "週末分析の予測と実績の照合結果、および今後の意思決定支援を含む JSON を出力してください。"
        ),
    })
    return content


def _parse_json(raw: str) -> dict:
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if m:
        try:
            return json.loads(m.group(1).strip())
        except json.JSONDecodeError:
            pass
    m = re.search(r"\{[\s\S]*\}", raw)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    raise HTTPException(status_code=500, detail="AIの応答をパースできませんでした。再度お試しください。")


async def analyze_nasdaq(
    text: str,
    images_b64: list[str],
    market_data: MarketData,
) -> TechnicalAnalysisResult:
    client = get_client()
    content = _build_content(text, images_b64, market_data)

    try:
        message = client.messages.create(
            model=settings.claude_model,
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.AuthenticationError:
        raise HTTPException(status_code=503, detail="APIキーが無効です。.env の ANTHROPIC_API_KEY を確認してください。")
    except anthropic.BadRequestError as e:
        if "credit balance" in str(e):
            raise HTTPException(status_code=503, detail="Anthropic API のクレジット残高が不足しています。")
        raise HTTPException(status_code=503, detail=f"APIリクエストエラー: {e}")
    except anthropic.APIError as e:
        raise HTTPException(status_code=503, detail=f"Anthropic API エラー: {e}")

    raw = message.content[0].text.strip()
    data = _parse_json(raw)
    return TechnicalAnalysisResult(market_data=market_data, **data)
