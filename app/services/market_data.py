import time
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

from app.models.analysis import MarketData

CACHE_TTL = 600  # 10分

_cache: MarketData | None = None
_cache_at: float = 0.0

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}
# NQ=F = NASDAQ 100 先物 (NQ1! 相当)
_SYMBOL = "NQ=F"
_URL_INTRADAY = f"https://query1.finance.yahoo.com/v8/finance/chart/{_SYMBOL}?interval=1m&range=1d"
_URL_HISTORY  = f"https://query1.finance.yahoo.com/v8/finance/chart/{_SYMBOL}?interval=1d&range=60d"


def _fetch_sync() -> MarketData:
    global _cache, _cache_at

    if _cache is not None and (time.monotonic() - _cache_at) < CACHE_TTL:
        return _cache

    try:
        with httpx.Client(headers=_HEADERS, timeout=15, follow_redirects=True) as client:
            r1 = client.get(_URL_INTRADAY)
            r1.raise_for_status()
            r2 = client.get(_URL_HISTORY)
            r2.raise_for_status()
    except Exception as e:
        if _cache is not None:
            return _cache
        raise HTTPException(status_code=503, detail=f"市場データの取得に失敗しました: {e}")

    try:
        # ── 当日の価格・前日比 ──────────────────────────
        intra = r1.json()["chart"]["result"][0]
        meta = intra["meta"]
        q = intra["indicators"]["quote"][0]

        current = round(float(meta["regularMarketPrice"]), 2)
        prev_close = round(float(meta["chartPreviousClose"]), 2)
        change = round(current - prev_close, 2)
        change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0

        today_closes = [c for c in q["close"] if c is not None]
        today_opens  = [o for o in q["open"]  if o is not None]
        today_highs  = [h for h in q["high"]  if h is not None]
        today_lows   = [l for l in q["low"]   if l is not None]
        today_vols   = [v for v in q["volume"] if v is not None]

        open_price = round(float(today_opens[0]),  2) if today_opens  else current
        high_price = round(float(max(today_highs)), 2) if today_highs else current
        low_price  = round(float(min(today_lows)),  2) if today_lows  else current
        volume     = int(sum(today_vols)) if today_vols else 0

        # ── 移動平均・過去30日終値 ──────────────────────
        hist = r2.json()["chart"]["result"][0]
        hq = hist["indicators"]["quote"][0]
        closes = [c for c in hq["close"] if c is not None]

        def ma(n: int) -> float | None:
            # 過去n日はprev_closeを含む日次終値から計算
            daily = closes[-(n - 1):] + [prev_close]  # 当日はまだ終値がないのでprev_closeで補完
            if len(daily) < n:
                return None
            return round(sum(daily[-n:]) / n, 2)

        recent_closes = [round(c, 2) for c in closes[-29:]] + [prev_close]

        _cache = MarketData(
            symbol=_SYMBOL,
            current_price=current,
            open_price=open_price,
            high_price=high_price,
            low_price=low_price,
            prev_close=prev_close,
            change=change,
            change_pct=change_pct,
            volume=volume,
            ma5=ma(5),
            ma20=ma(20),
            ma50=ma(50),
            recent_closes=recent_closes,
            as_of=datetime.now(timezone.utc).isoformat(),
        )
        _cache_at = time.monotonic()
        return _cache

    except (KeyError, IndexError, TypeError) as e:
        if _cache is not None:
            return _cache
        raise HTTPException(status_code=503, detail=f"市場データのパースに失敗しました: {e}")


async def fetch_nasdaq100_data() -> MarketData:
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _fetch_sync)
