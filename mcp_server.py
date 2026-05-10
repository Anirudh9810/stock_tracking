import pandas as pd
import yfinance as yf
from mcp.server.fastmcp import FastMCP
from typing import List, Optional, Dict, Any
import os
import json

# Initialize MCP Server
mcp = FastMCP("Stock Intelligence Server")

# Emergency Logger
def log_status(msg):
    with open("server_log.txt", "a") as f:
        f.write(f"{msg}\n")

log_status("--- Server Starting ---")

# Load the local lookup tables
NSE_DATA = "EQUITY_L.csv"
NASDAQ_DATA = "nasdaq_screener_1778226661520.csv"
WATCHLIST_FILE = "watchlist.json"

log_status(f"Files checked: {NSE_DATA}, {NASDAQ_DATA}")

# --- 1. Ticker Symbol Tools ---
@mcp.tool()
def lookup_symbol(query: str) -> str:
    """
    Searches for stock ticker symbols based on a company name.
    Returns matches from both NSE (India) and NASDAQ (US).
    """
    results = []
    
    # Search NSE
    if os.path.exists(NSE_DATA):
        try:
            nse_df = pd.read_csv(NSE_DATA)
            nse_matches = nse_df[nse_df['NAME OF COMPANY'].str.contains(query, case=False, na=False)]
            for _, row in nse_matches.head(10).iterrows():
                results.append(f"NSE: {row['SYMBOL']}.NS ({row['NAME OF COMPANY']})")
        except Exception as e:
            results.append(f"Error searching NSE: {str(e)}")

    # Search NASDAQ
    if os.path.exists(NASDAQ_DATA):
        try:
            nasdaq_df = pd.read_csv(NASDAQ_DATA)
            nas_matches = nasdaq_df[nasdaq_df['Name'].str.contains(query, case=False, na=False)]
            for _, row in nas_matches.head(10).iterrows():
                results.append(f"NASDAQ: {row['Symbol']} ({row['Name']})")
        except Exception as e:
            results.append(f"Error searching NASDAQ: {str(e)}")

    if not results:
        return f"No symbols found for '{query}'. Please try a more specific name."
    
    return "\n".join(results)

# --- 2. yfinance Intelligence Tools ---
@mcp.tool()
def get_stock_info(symbol: str) -> Dict[str, Any]:
    """Fetches real-time price, summary, and key ratios for a symbol."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        return {
            "Symbol": symbol,
            "Current Price": info.get("currentPrice"),
            "Currency": info.get("currency"),
            "Market Cap": info.get("marketCap"),
            "PE Ratio": info.get("trailingPE"),
            "52 Week High": info.get("fiftyTwoWeekHigh"),
            "52 Week Low": info.get("fiftyTwoWeekLow"),
            "Summary": info.get("longBusinessSummary", "No summary available.")[:300] + "..."
        }
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def get_stock_history(symbol: str, period: str = "1mo") -> str:
    """Fetches historical price data as JSON. Periods: 5d, 1mo, 3mo, 1y, etc."""
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period)
        if hist.empty:
            return json.dumps({"error": f"No data found for {symbol}."})
        rows = [
            {"date": str(d.date()), "close": round(float(c), 2)}
            for d, c in zip(hist.index, hist["Close"])
        ]
        return json.dumps({"symbol": symbol, "period": period, "data": rows})
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def get_recommendation(symbol: str) -> str:
    """Provides a Buy/Sell/Hold signal based on 50-day and 200-day moving averages."""
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1y")
        if len(hist) < 200: return "Insufficient data for technical analysis."
        
        current_price = hist['Close'].iloc[-1]
        ma50 = hist['Close'].tail(50).mean()
        ma200 = hist['Close'].tail(200).mean()
        
        if current_price > ma50 > ma200:
            return f"Recommendation: BUY. Reason: Price is trending up above major averages."
        elif current_price < ma50 < ma200:
            return f"Recommendation: SELL. Reason: Price is trending down below major averages."
        return f"Recommendation: HOLD. Reason: Price is range-bound."
    except Exception as e:
        return f"Error: {str(e)}"

# --- 3. Market Performance (Dynamic Gainers/Losers) ---
@mcp.tool()
def get_market_performance(market: str = "NSE", period: str = "5d") -> str:
    """Fetches top gainers and losers for the given period (5d, 1mo, 3mo, 6mo, 1y)."""
    if market == "NSE":
        tickers = ["ADANIENT.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "ASIANPAINT.NS", "AXISBANK.NS",
                   "BAJAJ-AUTO.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "HDFCBANK.NS", "TCS.NS", "RELIANCE.NS", "INFY.NS"]
    else:
        tickers = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "TSLA", "META", "NFLX", "AMD", "INTC"]

    try:
        data = yf.download(tickers, period=period, progress=False)['Close']
        if data.empty: return f"Market data unavailable for {market}."
        
        changes = []
        for ticker in tickers:
            series = data[ticker].dropna()
            if not series.empty:
                pct = ((series.iloc[-1] - series.iloc[0]) / series.iloc[0]) * 100
                changes.append((ticker, pct))
        
        changes.sort(key=lambda x: x[1], reverse=True)

        def build_entry(ticker, pct):
            series = data[ticker].dropna()
            sparkline = [
                {"date": str(d.date())[5:], "close": round(float(v), 2)}
                for d, v in zip(series.index, series)
            ]
            sign = "+" if pct >= 0 else ""
            return {
                "symbol": ticker,
                "change_pct": round(pct, 2),
                "change_label": f"{sign}{round(pct, 2)}%",
                "sparkline": sparkline,
            }

        gainers = [build_entry(t, c) for t, c in changes[:5]]
        losers  = [build_entry(t, c) for t, c in changes[-5:]]

        return json.dumps({"market": market, "gainers": gainers, "losers": losers})
    except Exception as e:
        return json.dumps({"error": str(e)})

# --- 4. Math Tools ---
@mcp.tool()
def math_calculate(operation: str, a: float, b: float) -> float:
    """Performs: add, subtract, multiply, divide."""
    if operation == "add": return a + b
    if operation == "subtract": return a - b
    if operation == "multiply": return a * b
    if operation == "divide": return a / b if b != 0 else 0
    return 0.0

@mcp.tool()
def compare_growth(val1_old: float, val1_new: float, val2_old: float, val2_new: float) -> str:
    """Compares the percentage growth between two different items."""
    growth1 = ((val1_new - val1_old) / val1_old) * 100 if val1_old != 0 else 0
    growth2 = ((val2_new - val2_old) / val2_old) * 100 if val2_old != 0 else 0
    diff = growth1 - growth2
    return f"Item 1 Growth: {round(growth1, 2)}%. Item 2 Growth: {round(growth2, 2)}%. Difference: {round(diff, 2)}%."

# --- 5. CRUD Tools (Watchlist) ---
@mcp.tool()
def manage_watchlist(action: str, symbol: Optional[str] = None) -> str:
    """Actions: 'add', 'remove', 'list' for managing your saved stock symbols."""
    watchlist = []
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE, 'r') as f:
            watchlist = json.load(f)
            
    if action == "add" and symbol:
        if symbol not in watchlist:
            watchlist.append(symbol)
            with open(WATCHLIST_FILE, 'w') as f: json.dump(watchlist, f)
            return f"Added {symbol}."
    elif action == "remove" and symbol:
        if symbol in watchlist:
            watchlist.remove(symbol)
            with open(WATCHLIST_FILE, 'w') as f: json.dump(watchlist, f)
            return f"Removed {symbol}."
    elif action == "list":
        return f"Watchlist: {', '.join(watchlist) if watchlist else 'Empty'}"
    return "Action completed."

if __name__ == "__main__":
    log_status("Starting mcp.run loop...")
    mcp.run(transport='stdio')
