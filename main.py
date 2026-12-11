from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
import yfinance as yf

app = FastAPI(
    title="TW & US Stock / ETF Watcher API",
    description="支援台股（上市/上櫃）、美股與 ETF 報價、漲跌幅及均線趨勢查詢",
    version="1.0.0",
)

DEFAULT_WATCHLIST = [
    "2330.TW",   # 台積電
    "0050.TW",   # 元大台灣50
    "00878.TW",  # 國泰永續高股息
    "NVDA",      # NVIDIA
    "AAPL",      # Apple
    "SPY",       # SPDR S&P 500 ETF
    "QQQ",       # Invesco QQQ
    "XLK",       # Technology Select Sector SPDR
    "TLT",       # iShares 20+ Year Treasury Bond ETF
    "GLD",       # SPDR Gold Shares
]


def _normalize_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if s.isdigit():
        return f"{s}.TW"
    return s


def _fetch_ticker_summary(symbol: str) -> dict:
    norm_symbol = _normalize_symbol(symbol)
    ticker = yf.Ticker(norm_symbol)
    hist = ticker.history(period="1mo")

    # 若純數字預設 .TW 查無資料，自動嘗試上櫃代號 .TWO
    if hist.empty and symbol.strip().isdigit():
        norm_symbol = f"{symbol.strip()}.TWO"
        ticker = yf.Ticker(norm_symbol)
        hist = ticker.history(period="1mo")

    if hist.empty:
        return {"symbol": symbol.upper(), "error": "查無行情資料，請確認代號是否正確"}

    closes = hist["Close"].dropna()
    latest_close = float(closes.iloc[-1])
    prev_close = float(closes.iloc[-2]) if len(closes) >= 2 else latest_close
    change = latest_close - prev_close
    change_pct = (change / prev_close) * 100 if prev_close != 0 else 0.0

    ma5 = float(closes.tail(5).mean()) if len(closes) >= 5 else latest_close
    ma20 = float(closes.tail(20).mean()) if len(closes) >= 20 else latest_close
    volume = int(hist["Volume"].iloc[-1]) if "Volume" in hist and not hist["Volume"].empty else 0
    market = "TW" if norm_symbol.endswith((".TW", ".TWO")) else "US"

    return {
        "symbol": norm_symbol,
        "market": market,
        "latest_date": str(closes.index[-1].date()),
        "close": round(latest_close, 2),
        "change": round(change, 2),
        "change_percent": round(change_pct, 2),
        "ma5": round(ma5, 2),
        "ma20": round(ma20, 2),
        "trend": "站上月線 (偏多)" if latest_close >= ma20 else "跌破月線 (偏弱)",
        "volume": volume,
    }


@app.get("/")
def health_check():
    return {"status": "ok", "service": "TW & US Stock / ETF Watcher"}


@app.get("/quote/{symbol}", summary="查詢單一台股、美股或 ETF 動向")
def get_single_quote(symbol: str):
    """
    - **台股上市**：輸入 `2330` 或 `2330.TW`
    - **台股上櫃**：輸入 `8069` 或 `8069.TWO`
    - **美股 / ETF**：輸入 `NVDA`、`SPY`、`QQQ`、`XLK`
    """
    result = _fetch_ticker_summary(symbol)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.get("/watchlist", summary="批次掃描台美股與 ETF 觀察清單")
def get_watchlist_quotes(
    symbols: Optional[str] = Query(
        default=None,
        description="以逗號分隔的股票代號，例如：2330,0050,NVDA,SPY,TLT。留空則使用預設清單。",
    )
):
    target_list: List[str] = (
        [s.strip() for s in symbols.split(",") if s.strip()]
        if symbols
        else DEFAULT_WATCHLIST
    )
    results = [_fetch_ticker_summary(sym) for sym in target_list]
    return {"count": len(results), "data": results}
