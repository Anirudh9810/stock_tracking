"""StockAI — pure Prefab UI within the standard 64rem container."""

from __future__ import annotations

from prefab_ui.actions.fetch import Fetch
from prefab_ui.actions.state import AppendState, SetState
from prefab_ui.actions.ui import ShowToast
from prefab_ui.app import PrefabApp
from prefab_ui.components import (
    Badge,
    Button,
    Card,
    CardContent,
    CardDescription,
    CardFooter,
    CardHeader,
    CardTitle,
    Column,
    Loader,
    Metric,
    Muted,
    P,
    Row,
    Separator,
    Text,
)
from prefab_ui.components.charts import LineChart, ChartSeries
from prefab_ui.components.control_flow import Else, If
from prefab_ui.components.control_flow.foreach import ForEach
from prefab_ui.components.grid import Grid, GridItem
from prefab_ui.components.heading import Heading
from prefab_ui.components.input import Input
from prefab_ui.components.markdown import Markdown
from prefab_ui.components.select import Select, SelectOption

API = "http://127.0.0.1:5001"

INITIAL_STATE = {
    "nifty_val":  "—",
    "nasdaq_val": "—",
    "nifty_up":   True,
    "nasdaq_up":  True,
    "messages": [{
        "role":       "bot",
        "text":       "Hello! I'm your AI Stock Agent. Ask me about any stock — live prices, charts, growth comparison, buy/sell recommendations.",
        "steps":      [],
        "stocks":     [],
        "market":     None,
        "chart_only": False,
    }],
    "watchlist":  [],
    "user_input": "",
    "wl_input":   "",
    "loading":    False,
    "model":      "gemini-2.5-flash",
    "period":     "5d",
}

FETCH_TICKER = Fetch.get(
    f"{API}/market-ticker",
    on_success=[
        SetState("nifty_val",  "{{ $result.nifty.formatted }}"),
        SetState("nasdaq_val", "{{ $result.nasdaq.formatted }}"),
        SetState("nifty_up",   "{{ $result.nifty.up }}"),
        SetState("nasdaq_up",  "{{ $result.nasdaq.up }}"),
    ],
)

FETCH_WATCHLIST = Fetch.get(
    f"{API}/watchlist",
    on_success=SetState("watchlist", "{{ $result }}"),
)

FETCH_WL_ADD = Fetch.post(
    f"{API}/watchlist",
    body={"symbol": "{{ wl_input }}"},
    on_success=[SetState("watchlist", "{{ $result }}"), SetState("wl_input", "")],
    on_error=ShowToast("Failed to add symbol", variant="error"),
)

SEND_ACTIONS = [
    SetState("loading", True),
    Fetch.post(
        f"{API}/ask",
        body={"message": "{{ user_input }}", "model": "{{ model }}", "period": "{{ period }}"},
        on_success=[
            AppendState("messages", {
                "role": "user", "text": "{{ user_input }}",
                "steps": [], "stocks": [], "market": None, "chart_only": False,
            }),
            AppendState("messages", {
                "role":       "bot",
                "text":       "{{ $result.text }}",
                "steps":      "{{ $result.steps }}",
                "stocks":     "{{ $result.stocks }}",
                "market":     "{{ $result.market }}",
                "chart_only": "{{ $result.chart_only }}",
            }),
            SetState("user_input", ""),
            SetState("loading", False),
        ],
        on_error=[
            AppendState("messages", {
                "role": "bot", "text": "❌ Error contacting agent.",
                "steps": [], "stocks": [], "market": None, "chart_only": False,
            }),
            SetState("loading", False),
        ],
    ),
]


def lk(loop_var: object) -> str:
    return str(loop_var).strip("{ }").strip()


def build_app() -> PrefabApp:
    with PrefabApp(
        title="StockAI",
        state=INITIAL_STATE,
        on_mount=[FETCH_TICKER, FETCH_WATCHLIST],
        connect_domains=["127.0.0.1:5001"],
    ) as app:

        with Column(gap=4):

            # ── Top header row ────────────────────────────────────────
            with Row(align="center", css_class="justify-between"):
                with Row(gap=2, align="center"):
                    Text("📈", css_class="text-2xl")
                    Heading("StockAI", level=2)
                with Row(gap=3, align="center"):
                    with Select(name="period"):
                        SelectOption(value="5d",  label="5 Days")
                        SelectOption(value="1mo", label="1 Month")
                        SelectOption(value="3mo", label="3 Months")
                        SelectOption(value="6mo", label="6 Months")
                        SelectOption(value="1y",  label="1 Year")
                    with Select(name="model"):
                        SelectOption(value="gemini-2.5-flash",       label="Gemini 2.5 Flash")
                        SelectOption(value="gemini-3-flash-preview",  label="Gemini 3 Flash")
                        SelectOption(value="gemini-2.0-flash-lite",   label="Gemini 2.0 Lite")
                        SelectOption(value="gemini-2.5-pro",          label="Gemini 2.5 Pro")
                    Badge("● Online", variant="success")

            # ── Market + Quick Actions row ────────────────────────────
            with Grid(columns=3, gap=4):

                # Market ticker
                with Card():
                    with CardHeader():
                        CardTitle("Market")
                        CardDescription("Live index snapshot")
                    with CardContent():
                        with Column(gap=3):
                            with Row(align="center", css_class="justify-between"):
                                Muted("NIFTY 50")
                                with If("{{ nifty_up }}"):
                                    Badge("{{ nifty_val }}", variant="success")
                                with Else():
                                    Badge("{{ nifty_val }}", variant="destructive")
                            Separator()
                            with Row(align="center", css_class="justify-between"):
                                Muted("NASDAQ")
                                with If("{{ nasdaq_up }}"):
                                    Badge("{{ nasdaq_val }}", variant="success")
                                with Else():
                                    Badge("{{ nasdaq_val }}", variant="destructive")

                # Quick actions
                with Card():
                    with CardHeader():
                        CardTitle("Quick Actions")
                    with CardContent():
                        with Column(gap=2):
                            Button(
                                "📊 Market Overview",
                                variant="outline",
                                css_class="w-full justify-start",
                                on_click=[
                                    SetState("user_input", "Show me the top 5 gainers and bottom 5 losers in NSE"),
                                ] + SEND_ACTIONS,
                            )
                            Button(
                                "⭐ My Watchlist",
                                variant="outline",
                                css_class="w-full justify-start",
                                on_click=[
                                    SetState("user_input", "Show performance and price history for each stock in my watchlist"),
                                ] + SEND_ACTIONS,
                            )

                # Watchlist
                with Card():
                    with CardHeader():
                        CardTitle("Watchlist")
                    with CardContent():
                        with Column(gap=2):
                            with Row(gap=2):
                                Input(name="wl_input", placeholder="e.g. AAPL", css_class="flex-1")
                                Button("+", on_click=FETCH_WL_ADD)
                            with Column(gap=1):
                                with ForEach("watchlist") as sym:
                                    key = lk(sym)
                                    with Row(align="center", css_class="justify-between"):
                                        Button(
                                            f"{{{{ {key} }}}}",
                                            variant="link",
                                            css_class="p-0 h-auto",
                                            on_click=SetState("user_input", f"Give me a full analysis of {{{{ {key} }}}}"),
                                        )
                                        Button(
                                            "✕",
                                            variant="ghost",
                                            css_class="p-0 h-auto text-xs",
                                            on_click=Fetch.delete(
                                                f"{API}/watchlist/{{{{ {key} }}}}",
                                                on_success=SetState("watchlist", "{{ $result }}"),
                                            ),
                                        )

            Separator()

            # ── Chat messages ─────────────────────────────────────────
            with Column(gap=3):
                with ForEach("messages") as msg:
                    key = lk(msg)

                    # Bot message
                    with If(f"{{{{ {key}.role == 'bot' }}}}"):
                        with Column(gap=3):

                            # Tool steps
                            with ForEach(f"{key}.steps") as step:
                                sk = lk(step)
                                with Card():
                                    with CardContent(css_class="py-2 px-4"):
                                        with Row(gap=2, align="center"):
                                            with If(f"{{{{ {sk}.done }}}}"):
                                                Badge("✓", variant="success")
                                                Muted(f"{{{{ {sk}.tool }}}} → {{{{ {sk}.preview }}}}")
                                            with Else():
                                                Loader(size="sm")
                                                Muted(f"{{{{ {sk}.tool }}}} ...")

                            # Answer text — hidden for market/watchlist chart-only responses
                            with If(f"{{{{ !{key}.chart_only }}}}"):
                                with Card():
                                    with CardContent(css_class="pt-4"):
                                        Markdown(f"{{{{ {key}.text }}}}")

                            # ── Per-stock cards (search results only, hidden during market overview) ──
                            with If(f"{{{{ !{key}.market }}}}"):
                                with ForEach(f"{key}.stocks") as stock:
                                    sk = lk(stock)
                                    with Card():
                                        with CardHeader():
                                            with Row(align="center", css_class="justify-between"):
                                                CardTitle(f"{{{{ {sk}.symbol }}}}")
                                                with If(f"{{{{ {sk}.metrics.change_pct >= 0 }}}}"):
                                                    Badge(f"{{{{ {sk}.metrics.change }}}}", variant="success")
                                                with Else():
                                                    Badge(f"{{{{ {sk}.metrics.change }}}}", variant="destructive")
                                        with CardContent():
                                            with Column(gap=3):
                                                with If(f"{{{{ {sk}.metrics.price }}}}"):
                                                    with Grid(columns=3, gap=3):
                                                        with Card():
                                                            with CardContent(css_class="pt-4"):
                                                                Metric(
                                                                    label="Price",
                                                                    value=f"{{{{ {sk}.metrics.price }}}}",
                                                                    delta=f"{{{{ {sk}.metrics.change }}}}",
                                                                )
                                                        with Card():
                                                            with CardContent(css_class="pt-4"):
                                                                Metric(label="Market Cap", value=f"{{{{ {sk}.metrics.market_cap }}}}")
                                                        with Card():
                                                            with CardContent(css_class="pt-4"):
                                                                Metric(label="P/E Ratio", value=f"{{{{ {sk}.metrics.pe_ratio }}}}")
                                                with If(f"{{{{ {sk}.chart.length > 0 }}}}"):
                                                    LineChart(
                                                        data=f"{{{{ {sk}.chart }}}}",
                                                        series=[ChartSeries(dataKey="close", label="Close Price")],
                                                        x_axis="date",
                                                        height=200,
                                                        show_dots=False,
                                                        show_legend=False,
                                                        show_tooltip=True,
                                                        show_grid=True,
                                                    )

                            # ── Market overview: gainers + losers, charts only ──
                            with If(f"{{{{ {key}.market }}}}"):
                                with Column(gap=3):
                                    with Card():
                                        with CardHeader():
                                            CardTitle("📈 Top 5 Gainers")
                                        with CardContent():
                                            with Column(gap=2):
                                                with ForEach(f"{key}.market.gainers") as g:
                                                    gk = lk(g)
                                                    with Card():
                                                        with CardHeader():
                                                            with Row(align="center", css_class="justify-between"):
                                                                CardTitle(f"{{{{ {gk}.symbol }}}}")
                                                                Badge(f"{{{{ {gk}.change_label }}}}", variant="success")
                                                        with CardContent():
                                                            LineChart(
                                                                data=f"{{{{ {gk}.sparkline }}}}",
                                                                series=[ChartSeries(dataKey="close", label="Price")],
                                                                x_axis="date",
                                                                height=120,
                                                                show_dots=False,
                                                                show_legend=False,
                                                                show_tooltip=True,
                                                                show_grid=False,
                                                            )
                                    with Card():
                                        with CardHeader():
                                            CardTitle("📉 Top 5 Losers")
                                        with CardContent():
                                            with Column(gap=2):
                                                with ForEach(f"{key}.market.losers") as lo:
                                                    lok = lk(lo)
                                                    with Card():
                                                        with CardHeader():
                                                            with Row(align="center", css_class="justify-between"):
                                                                CardTitle(f"{{{{ {lok}.symbol }}}}")
                                                                Badge(f"{{{{ {lok}.change_label }}}}", variant="destructive")
                                                        with CardContent():
                                                            LineChart(
                                                                data=f"{{{{ {lok}.sparkline }}}}",
                                                                series=[ChartSeries(dataKey="close", label="Price")],
                                                                x_axis="date",
                                                                height=120,
                                                                show_dots=False,
                                                                show_legend=False,
                                                                show_tooltip=True,
                                                                show_grid=False,
                                                            )

                    # User message — right-aligned
                    with If(f"{{{{ {key}.role == 'user' }}}}"):
                        with Row(css_class="justify-end"):
                            with Card(css_class="max-w-lg"):
                                with CardContent(css_class="pt-4"):
                                    P(f"{{{{ {key}.text }}}}")

            # ── Loading indicator ─────────────────────────────────────
            with If("{{ loading }}"):
                with Card():
                    with CardContent(css_class="py-3"):
                        with Row(gap=2, align="center"):
                            Loader(size="sm", variant="pulse")
                            Muted("Agent is thinking...")

            # ── Input bar ─────────────────────────────────────────────
            with Card():
                with CardContent(css_class="pt-4"):
                    with Row(gap=2):
                        Input(
                            name="user_input",
                            placeholder="Ask about any stock (e.g. 'How is Reliance doing?')",
                            css_class="flex-1",
                        )
                        Button("Send ➤", on_click=SEND_ACTIONS)

    return app


stock_app = build_app()

if __name__ == "__main__":
    html = stock_app.html()
    with open("stock_ui.html", "w") as f:
        f.write(html)
    print("✅ Exported to stock_ui.html")
