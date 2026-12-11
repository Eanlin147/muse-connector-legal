from fastapi import FastAPI
import yfinance as yf

app = FastAPI(title="Stock Watcher API", version="1.0.0")

@app.get("/quote/{ticker}")
def get_stock_quote(ticker: str):
    """輸入股票代號取得最新收盤價與漲跌幅（台股請加 .TW，例如 2330.TW）"""
    stock = yf.Ticker(ticker)
    hist = stock.history(period="5d")
    if hist.empty:
        return {"error": f"找不到代號 {ticker} 的資料"}

    latest_close = float(hist["Close"].iloc[-1])
    prev_close = float(hist["Close"].iloc[-2]) if len(hist) > 1 else latest_close
    change_pct = ((latest_close - prev_close) / prev_close) * 100

    return {
        "ticker": ticker.upper(),
        "latest_price": round(latest_close, 2),
        "change_percent": f"{round(change_pct, 2)}%"
    }
