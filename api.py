"""
FastAPI backend — replaces app.py (Flask).

Key differences from Flask:
- FastAPI is async-native: route functions use `async def` instead of `def`
- Streaming uses `StreamingResponse` with an async generator — no threading needed
- Request bodies are declared as Pydantic models (typed, auto-validated)
- `asyncio.Queue` replaces `queue.Queue` since everything runs in one event loop
"""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager

import yfinance as yf
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent import StockAgent

# ---------------------------------------------------------------------------
# Pydantic request models
# FastAPI reads the JSON body and validates it automatically.
# If a required field is missing, FastAPI returns a 422 error — no manual
# checks needed.
# ---------------------------------------------------------------------------

class AskRequest(BaseModel):
    message: str
    model: str = "gemini-2.5-flash"
    period: str = "5d"

class WatchlistAddRequest(BaseModel):
    symbol: str

# ---------------------------------------------------------------------------
# Startup / shutdown — FastAPI's lifespan replaces Flask's global setup code.
# The agent is created once when the server starts and reused across requests.
# ---------------------------------------------------------------------------

WATCHLIST_FILE = "watchlist.json"
agent: StockAgent | None = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent
    agent = StockAgent(model_name="gemini-2.5-flash")
    print("🚀 Stock API starting...")
    yield  # server runs here
    print("🛑 Shutting down.")

app = FastAPI(lifespan=lifespan)

# Allow Prefab's local dev server (port 5175) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5175", "http://127.0.0.1:5175", "null"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Watchlist helpers
# ---------------------------------------------------------------------------

def load_watchlist() -> list[str]:
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE) as f:
            return json.load(f)
    return []

def save_watchlist(wl: list[str]) -> None:
    with open(WATCHLIST_FILE, "w") as f:
        json.dump(wl, f)

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/watchlist")
async def get_watchlist():
    return load_watchlist()

@app.post("/watchlist")
async def add_to_watchlist(body: WatchlistAddRequest):
    symbol = body.symbol.upper().strip()
    wl = load_watchlist()
    if symbol not in wl:
        wl.append(symbol)
        save_watchlist(wl)
    return wl

@app.delete("/watchlist/{symbol}")
async def remove_from_watchlist(symbol: str):
    wl = [s for s in load_watchlist() if s != symbol.upper()]
    save_watchlist(wl)
    return wl

@app.get("/market-ticker")
async def market_ticker():
    """
    Runs yfinance in a thread pool so it doesn't block the async event loop.
    FastAPI's `asyncio.to_thread` equivalent is `run_in_executor` — but
    FastAPI also accepts blocking code in sync functions run via threadpool.
    Here we use asyncio.to_thread explicitly for clarity.
    """
    def _fetch():
        raw = yf.download(["^NSEI", "^IXIC"], period="2d", progress=False)
        close = raw["Close"]
        result = {}
        for sym, key in [("^NSEI", "nifty"), ("^IXIC", "nasdaq")]:
            series = close[sym].dropna()
            if len(series) >= 2:
                prev, last = float(series.iloc[-2]), float(series.iloc[-1])
                pct = ((last - prev) / prev) * 100
                sign = "+" if pct >= 0 else ""
                result[key] = {
                    "value": round(last, 2),
                    "change": round(pct, 2),
                    "up": pct >= 0,
                    "formatted": f"{last:,.2f} ({sign}{pct:.2f}%)",
                }
            elif len(series) == 1:
                v = round(float(series.iloc[-1]), 2)
                result[key] = {"value": v, "change": 0.0, "up": True, "formatted": f"{v:,.2f}"}
            else:
                result[key] = {"value": None, "change": 0.0, "up": True, "formatted": "N/A"}
        return result

    result = await asyncio.to_thread(_fetch)
    return result

def _fmt_metrics(parsed: dict) -> dict:
    price = parsed.get("Current Price") or parsed.get("price")
    mc    = parsed.get("Market Cap") or parsed.get("market_cap") or 0
    pe    = parsed.get("PE Ratio") or parsed.get("pe_ratio")
    chg   = parsed.get("Day Change %") or parsed.get("change_percent") or 0
    if isinstance(chg, str):
        chg = float(chg.replace("%", "").replace("+", ""))
    sign   = "+" if chg >= 0 else ""
    mc_fmt = f"${mc/1e9:.1f}B" if mc and mc >= 1e9 else (f"${mc/1e6:.0f}M" if mc else "N/A")
    return {
        "symbol":     parsed.get("Symbol") or parsed.get("symbol", ""),
        "price":      f"${price:,.2f}" if price else "N/A",
        "change":     f"{sign}{chg:.2f}%",
        "change_pct": chg,
        "market_cap": mc_fmt,
        "pe_ratio":   str(round(float(pe), 1)) if pe else "N/A",
    }


def _extract_stocks(steps: list[dict]) -> tuple[list[dict], dict | None]:
    """
    Parse all tool results and return:
      - stocks: one entry per symbol with metrics + chart
      - market: market overview data if get_market_performance was called
    """
    info_by_sym: dict[str, dict]       = {}
    hist_by_sym: dict[str, list[dict]] = {}
    market_data: dict | None           = None

    for step in steps:
        tool = step.get("tool", "")
        full = step.get("full_result", "")
        if not full:
            continue
        try:
            parsed = json.loads(full)
        except Exception:
            continue

        if tool == "get_stock_info" and isinstance(parsed, dict) and not parsed.get("error"):
            sym = parsed.get("Symbol") or parsed.get("symbol", "")
            if sym:
                info_by_sym[sym] = _fmt_metrics(parsed)

        elif tool == "get_stock_history" and isinstance(parsed, dict) and "data" in parsed:
            sym = parsed.get("symbol", "")
            if sym:
                hist_by_sym[sym] = [
                    {"date": r["date"][5:], "close": r["close"]}
                    for r in parsed["data"][-30:]
                ]

        elif tool == "get_market_performance" and isinstance(parsed, dict) and not parsed.get("error"):
            market_data = parsed

    all_syms = sorted(set(list(info_by_sym) + list(hist_by_sym)))
    stocks = [
        {"symbol": sym, "metrics": info_by_sym.get(sym, {}), "chart": hist_by_sym.get(sym, [])}
        for sym in all_syms
    ]
    return stocks, market_data


@app.post("/ask")
async def ask(body: AskRequest):
    """Non-streaming endpoint for Prefab's Fetch action.
    Returns the final answer + tool steps + chart data + metrics as JSON."""
    if not body.message.strip():
        return {"error": "Empty message"}

    steps = []

    def on_event(evt: dict):
        if evt["type"] == "tool_start":
            args = ", ".join(f"{k}={v}" for k, v in evt.get("args", {}).items())
            steps.append({"tool": evt["tool"], "args": args, "done": False, "preview": "", "full_result": ""})
        elif evt["type"] == "tool_end":
            for s in steps:
                if s["tool"] == evt["tool"] and not s["done"]:
                    s["done"] = True
                    result_str = str(evt.get("result", ""))
                    s["preview"] = result_str[:80]
                    s["full_result"] = result_str  # full for chart/metrics parsing
                    break

    # Inject selected period so agent passes it to ALL tool calls that accept period
    period_label = {"5d": "5 days", "1mo": "1 month", "3mo": "3 months", "6mo": "6 months", "1y": "1 year"}
    period_hint = period_label.get(body.period, "5 days")
    augmented = (
        f"{body.message} "
        f"(IMPORTANT: use period='{body.period}' for ALL tool calls that accept a period parameter, "
        f"including get_market_performance and get_stock_history. The selected time range is {period_hint}.)"
    )

    # Suppress text for market overview / watchlist — charts speak for themselves
    chart_only_keywords = ["top 5 gainers", "top gainers", "top losers", "market overview",
                           "performance", "watchlist", "price history"]
    chart_only = any(kw in body.message.lower() for kw in chart_only_keywords)

    answer = await agent.run_query(augmented, body.model, on_event=on_event)
    stocks, market = _extract_stocks(steps)
    for s in steps:
        s.pop("full_result", None)
    return {"text": answer, "steps": steps, "stocks": stocks, "market": market, "chart_only": chart_only}

@app.post("/ask/stream")
async def ask_stream(body: AskRequest):
    """
    SSE streaming endpoint.

    In Flask we needed a background thread + queue because Flask is sync.
    In FastAPI everything is async, so we use asyncio.Queue directly.
    The agent puts events into the queue; this generator reads and yields them
    as SSE-formatted strings.

    SSE format: each message is `data: <json>\\n\\n`
    The browser's EventSource or a manual fetch+ReadableStream reads these.
    """
    if not body.message.strip():
        return {"error": "Empty message"}

    queue: asyncio.Queue = asyncio.Queue()

    def on_event(evt: dict):
        # agent.py calls this synchronously from inside an async context,
        # so we use call_soon_threadsafe to safely put into the async queue
        asyncio.get_event_loop().call_soon_threadsafe(queue.put_nowait, evt)

    async def run_agent():
        try:
            await agent.run_query(body.message, body.model, on_event=on_event)
        except Exception as e:
            await queue.put({"type": "error", "text": str(e)})
        finally:
            await queue.put(None)  # sentinel — signals end of stream

    async def event_stream():
        asyncio.create_task(run_agent())
        while True:
            evt = await queue.get()
            if evt is None:
                break
            yield f"data: {json.dumps(evt)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

if __name__ == "__main__":
    import uvicorn
    # uvicorn is the ASGI server that runs FastAPI.
    # ASGI (vs Flask's WSGI) is the async-capable server standard.
    uvicorn.run(app, host="127.0.0.1", port=5001, log_level="info")
