# StockAI — AI-Powered Stock Intelligence Dashboard

A conversational stock analysis tool powered by Google Gemini, built with a Python-native UI using Prefab, a FastAPI backend, and an MCP (Model Context Protocol) tool server. Ask questions in plain English and get live prices, charts, recommendations, and market overviews.

---

## What It Does

- **Conversational stock queries** — ask "How is Reliance doing?" or "Compare AAPL and MSFT" and get structured answers with charts
- **Live market data** — real-time prices via yfinance for NSE (India) and NASDAQ (US)
- **Market Overview** — top 5 gainers and bottom 5 losers with line charts for any time period
- **Watchlist** — save stocks, view their performance charts on demand
- **Adjustable time period** — 5 days, 1 month, 3 months, 6 months, or 1 year via a dropdown
- **Multiple AI models** — switch between Gemini 2.5 Flash, Gemini 3 Flash, Gemini 2.0 Lite, and Gemini 2.5 Pro
- **Tool call trace** — see exactly which tools the agent called and what they returned

---

## Architecture

```
Browser (Prefab UI)
      │
      │  HTTP (Fetch actions)
      ▼
FastAPI backend  (api.py — port 5001)
      │
      │  async calls
      ▼
StockAgent  (agent.py)
      │
      │  MCP stdio protocol
      ▼
MCP Tool Server  (mcp_server.py)
      │
      ├── yfinance  (live market data)
      ├── EQUITY_L.csv  (NSE ticker lookup)
      └── nasdaq_screener.csv  (NASDAQ ticker lookup)
```

### Key files

| File | Purpose |
|------|---------|
| `prefab_app.py` | Entire frontend — Python components compiled to React by Prefab |
| `api.py` | FastAPI backend — handles chat, market ticker, watchlist endpoints |
| `agent.py` | Google Gemini agent — orchestrates tool calls via MCP |
| `mcp_server.py` | MCP tool server — 8 tools for stock data, watchlist, math |
| `app.py` | Original Flask frontend (kept for reference, not used in current stack) |
| `watchlist.json` | Persisted watchlist (auto-created on first add) |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | [Prefab UI](https://prefab.prefect.io) — Python-native React components |
| Backend | FastAPI + Uvicorn |
| AI Brain | Google Gemini (via `google-genai`) |
| Tool Protocol | MCP (Model Context Protocol) via FastMCP |
| Market Data | yfinance |
| Data lookup | pandas + CSV files (NSE, NASDAQ) |

---

## Setup

### 1. Prerequisites

- Python 3.10 or higher
- `uv` package manager ([install](https://docs.astral.sh/uv/))
- A Google Gemini API key ([get one free](https://aistudio.google.com/app/apikey))

### 2. Install dependencies

```bash
uv sync
```

### 3. Set your API key

Create a `.env` file in the project root:

```
GEMINI_API_KEY=your_key_here
```

### 4. Run the app

You need **two terminals** running simultaneously.

**Terminal 1 — FastAPI backend:**
```bash
uv run python api.py
```
The API starts at `http://127.0.0.1:5001`

**Terminal 2 — Prefab frontend:**
```bash
uv run prefab serve prefab_app.py:stock_app --reload
```
The UI opens at `http://127.0.0.1:5175`

Open your browser at **http://127.0.0.1:5175**

---

## How to Use

### Chat
Type any question in the input bar and press **Send**:
- `"How is AAPL doing?"`
- `"Compare growth of TCS.NS and INFY.NS"`
- `"Give me a buy/sell recommendation for RELIANCE.NS"`
- `"What are the top gainers in NASDAQ?"`

### Quick Actions (sidebar)
- **📊 Market Overview** — instantly shows top 5 gainers and bottom 5 losers for the selected period, with a line chart per stock
- **⭐ My Watchlist** — shows a line chart for each stock you've saved

### Watchlist
- Type a ticker symbol (e.g. `AAPL`, `RELIANCE.NS`) in the watchlist input and press **+**
- Click a symbol to get its full analysis
- Press **✕** to remove it

### Time Period Dropdown
Select from **5 Days / 1 Month / 3 Months / 6 Months / 1 Year** — this controls the chart window for all queries including Market Overview and Watchlist.

### Model Dropdown
Switch between Gemini models mid-session. Gemini 2.5 Flash is the default (fastest and most capable for most queries).

---

## MCP Tools (what the agent can call)

| Tool | What it does |
|------|-------------|
| `lookup_symbol` | Search for a ticker by company name in NSE or NASDAQ CSV data |
| `get_stock_info` | Live price, market cap, P/E ratio, 52-week high/low |
| `get_stock_history` | Historical OHLC data as JSON for any period |
| `get_recommendation` | Buy/Sell/Hold based on 50-day and 200-day moving averages |
| `get_market_performance` | Top 5 gainers and losers with sparkline data for any period |
| `compare_growth` | Percentage growth comparison between two values |
| `math_calculate` | Basic arithmetic (add, subtract, multiply, divide) |
| `manage_watchlist` | Add, remove, or list watchlist symbols |

---

## UI Architecture (Prefab)

The entire frontend is written in Python — no HTML, no JavaScript, no CSS files. Prefab compiles Python component trees into a React app served via its dev server.

**Key Prefab patterns used:**

```python
# State binding — {{ key }} updates live in the UI
Badge("{{ nifty_val }}", variant="success")

# Conditional rendering
with If("{{ nifty_up }}"):
    Badge("{{ nifty_val }}", variant="success")
with Else():
    Badge("{{ nifty_val }}", variant="destructive")

# Loop rendering
with ForEach("watchlist") as sym:
    key = str(sym).strip("{ }").strip()
    Button(f"{{{{ {key} }}}}", on_click=SetState("user_input", ...))

# HTTP actions — call the FastAPI backend
Fetch.post(f"{API}/ask",
    body={"message": "{{ user_input }}", "model": "{{ model }}"},
    on_success=[AppendState("messages", {...}), SetState("loading", False)],
)
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|---------|-------------|
| `GET` | `/market-ticker` | NIFTY 50 and NASDAQ current values with % change |
| `POST` | `/ask` | Send a message to the agent, returns text + tool steps + chart data |
| `GET` | `/watchlist` | Get saved watchlist |
| `POST` | `/watchlist` | Add a symbol to watchlist |
| `DELETE` | `/watchlist/{symbol}` | Remove a symbol from watchlist |

### `/ask` response shape

```json
{
  "text": "Here is the analysis for AAPL...",
  "steps": [
    {"tool": "get_stock_info", "args": "symbol=AAPL", "done": true, "preview": "..."}
  ],
  "stocks": [
    {
      "symbol": "AAPL",
      "metrics": {"price": "$293.32", "change": "+1.2%", "market_cap": "$4.3T", "pe_ratio": "35.5"},
      "chart": [{"date": "05-04", "close": 276.83}, ...]
    }
  ],
  "market": {
    "gainers": [{"symbol": "ASIANPAINT.NS", "change_label": "+6.2%", "sparkline": [...]}],
    "losers":  [{"symbol": "BAJFINANCE.NS", "change_label": "-3.1%", "sparkline": [...]}]
  },
  "chart_only": false
}
```

---

## Notes

- **NSE symbols** use the `.NS` suffix (e.g. `RELIANCE.NS`, `TCS.NS`)
- **NASDAQ symbols** use plain tickers (e.g. `AAPL`, `MSFT`)
- The watchlist is stored in `watchlist.json` in the project root
- The agent enforces the selected time period for all tool calls — changing the dropdown affects the next query
- `app.py` + `templates/index.html` is the original Flask/HTML version of the app — it still works independently on port 5001 if you run `python app.py`
