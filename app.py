from flask import Flask, render_template, request, jsonify, Response, stream_with_context
from agent import StockAgent
import asyncio
import threading
import os
import json
import queue
import yfinance as yf

app = Flask(__name__)

WATCHLIST_FILE = "watchlist.json"

agent_loop = asyncio.new_event_loop()
agent = StockAgent(model_name="gemini-2.5-flash")

def start_background_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_forever()

threading.Thread(target=start_background_loop, args=(agent_loop,), daemon=True).start()

def run_async(coro):
    future = asyncio.run_coroutine_threadsafe(coro, agent_loop)
    return future.result(timeout=180)

# --- Watchlist helpers ---

def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE, 'r') as f:
            return json.load(f)
    return []

def save_watchlist(wl):
    with open(WATCHLIST_FILE, 'w') as f:
        json.dump(wl, f)

# --- Routes ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/ask/stream', methods=['POST'])
def ask_stream():
    """SSE endpoint — streams tool-call events then the final answer."""
    data = request.json
    user_message = data.get('message', '').strip()
    model_name = data.get('model', 'gemini-2.5-flash')

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    event_queue = queue.Queue()

    def on_event(evt):
        event_queue.put(evt)

    def run_agent():
        try:
            run_async(agent.run_query(user_message, model_name, on_event=on_event))
        except Exception as e:
            event_queue.put({"type": "error", "text": str(e)})
        finally:
            event_queue.put(None)  # sentinel

    threading.Thread(target=run_agent, daemon=True).start()

    def generate():
        while True:
            evt = event_queue.get()
            if evt is None:
                break
            yield f"data: {json.dumps(evt)}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
        }
    )

# --- Watchlist API ---

@app.route('/watchlist', methods=['GET'])
def get_watchlist():
    return jsonify(load_watchlist())

@app.route('/watchlist', methods=['POST'])
def add_to_watchlist():
    symbol = request.json.get('symbol', '').upper().strip()
    if not symbol:
        return jsonify({"error": "No symbol provided"}), 400
    wl = load_watchlist()
    if symbol not in wl:
        wl.append(symbol)
        save_watchlist(wl)
    return jsonify(wl)

@app.route('/watchlist/<symbol>', methods=['DELETE'])
def remove_from_watchlist(symbol):
    symbol = symbol.upper()
    wl = load_watchlist()
    wl = [s for s in wl if s != symbol]
    save_watchlist(wl)
    return jsonify(wl)

# --- Market ticker API ---

@app.route('/market-ticker')
def market_ticker():
    try:
        raw = yf.download(["^NSEI", "^IXIC"], period="2d", progress=False)
        close = raw['Close'] if 'Close' in raw.columns.get_level_values(0) else raw
        result = {}
        for sym, key in [("^NSEI", "nifty"), ("^IXIC", "nasdaq")]:
            series = close[sym].dropna()
            if len(series) >= 2:
                prev, last = float(series.iloc[-2]), float(series.iloc[-1])
                pct = ((last - prev) / prev) * 100
                result[key] = {"value": round(last, 2), "change": round(pct, 2)}
            elif len(series) == 1:
                result[key] = {"value": round(float(series.iloc[-1]), 2), "change": 0.0}
            else:
                result[key] = {"value": None, "change": 0.0}
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("🚀 Stock Tracker UI starting at http://127.0.0.1:5001")
    app.run(debug=True, port=5001, use_reloader=False)
