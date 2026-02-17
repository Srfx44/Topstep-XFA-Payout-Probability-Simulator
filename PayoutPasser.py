import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from io import StringIO

# ──────────────────────────── Page Config ────────────────────────────
st.set_page_config(
    page_title="Topstep XFA Payout Simulator",
    page_icon="$",
    layout="wide",
    menu_items={
        "Get help": None,
        "Report a Bug": None,
        "About": None,
    },
)

# ──────────────────────────── Custom CSS ─────────────────────────────
st.markdown("""
<style>
    /* Hide deploy button */
    .stDeployButton { display: none; }
    header [data-testid="stToolbar"] { display: none; }

    /* Global */
    .block-container { padding-top: 2rem; }

    /* Metric cards */
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #0f3460;
        border-radius: 12px;
        padding: 20px 24px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }
    div[data-testid="stMetric"] label {
        color: #a8b2d1 !important;
        font-size: 0.9rem !important;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        font-size: 2.4rem !important;
        font-weight: 700 !important;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1117 0%, #161b22 100%);
    }
    section[data-testid="stSidebar"] .stMarkdown h1,
    section[data-testid="stSidebar"] .stMarkdown h2,
    section[data-testid="stSidebar"] .stMarkdown h3 {
        color: #58a6ff;
    }

    /* Success / Error banners */
    .payout-banner {
        background: linear-gradient(135deg, #0d4b2d 0%, #1a6b3c 100%);
        border: 1px solid #2ea043;
        border-radius: 12px;
        padding: 24px;
        text-align: center;
        margin-bottom: 1rem;
    }
    .ruin-banner {
        background: linear-gradient(135deg, #4b0d0d 0%, #6b1a1a 100%);
        border: 1px solid #da3633;
        border-radius: 12px;
        padding: 24px;
        text-align: center;
        margin-bottom: 1rem;
    }
    .banner-pct {
        font-size: 3rem;
        font-weight: 800;
        margin: 0;
    }
    .banner-label {
        font-size: 1rem;
        text-transform: uppercase;
        letter-spacing: 2px;
        opacity: 0.85;
    }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────── Header ─────────────────────────────────
st.markdown("# Topstep XFA Payout Probability Simulator")
st.markdown(
    "Upload your **TradingView backtest CSV** and run a Monte Carlo simulation "
    "to estimate your probability of reaching payout on a **Topstep 50k Express Funded Account**."
)
st.divider()

# ──────────────────────────── Sidebar ────────────────────────────────
with st.sidebar:
    st.header("Simulation Settings")

    num_iterations = st.number_input(
        "Number of Iterations",
        min_value=100,
        max_value=100_000,
        value=10_000,
        step=1_000,
        help="How many random shuffles to run.",
    )

    st.divider()
    st.subheader("Topstep 50k XFA Rules")
    starting_balance = st.number_input("Starting Balance ($)", value=50_000, min_value=1_000, step=5_000)
    max_trailing_dd = st.number_input("Max Trailing Drawdown ($)", value=2_000, min_value=100, step=500)
    winning_day_threshold = st.number_input("Winning Day Threshold ($)", value=200, min_value=1, step=50)
    required_winning_days = st.number_input("Required Winning Days", value=5, min_value=1, step=1)

    st.divider()
    st.caption("Drawdown is **End-of-Day trailing**. The floor only rises when a new EOD equity peak is set.")

# ──────────────────────────── CSV Upload ─────────────────────────────
uploaded_file = st.file_uploader(
    "Upload TradingView Backtest CSV",
    type=["csv"],
    help="Must contain columns: Trade #, Type, Date and time, Net P&L USD, Adverse excursion USD",
)

if uploaded_file is None:
    st.info("Upload a CSV file to get started.")
    st.stop()

# ──────────────────────────── Parse CSV ──────────────────────────────
@st.cache_data
def parse_csv(file_bytes: bytes) -> tuple:
    """Parse uploaded CSV and return daily summary + per-trade P&L for stats."""
    raw = pd.read_csv(StringIO(file_bytes.decode("utf-8")))

    # Normalize column names (strip whitespace, decode HTML entities like &amp; -> &)
    raw.columns = raw.columns.str.strip().str.replace("&amp;", "&", regex=False)

    required = {"Type", "Date and time", "Net P&L USD", "Adverse excursion USD"}
    missing = required - set(raw.columns)
    if missing:
        st.error(f"CSV is missing required columns: {missing}")
        st.stop()

    # Filter to EXIT rows only.
    # TradingView lists every trade with two rows (Entry + Exit).
    # Net P&L is duplicated on both rows -- keep only Exits to avoid double-counting.
    raw["Type"] = raw["Type"].astype(str).str.strip()
    exit_mask = raw["Type"].str.contains("Exit", case=False, na=False)
    exits = raw[exit_mask].copy()

    if exits.empty:
        st.error("No 'Exit' rows found in the CSV. Make sure the Type column contains entry/exit labels.")
        st.stop()

    # Parse date (date-only, no time)
    exits["Date"] = pd.to_datetime(exits["Date and time"]).dt.date

    # Ensure numeric
    exits["Net P&L USD"] = pd.to_numeric(exits["Net P&L USD"], errors="coerce").fillna(0)
    exits["Adverse excursion USD"] = pd.to_numeric(exits["Adverse excursion USD"], errors="coerce").fillna(0)

    # Per-trade P&L series (for largest winner / loser stats)
    trade_pnls = exits["Net P&L USD"].values.copy()

    # Group by date
    daily = exits.groupby("Date").agg(
        Daily_PnL=("Net P&L USD", "sum"),
        Worst_Adverse_Excursion=("Adverse excursion USD", "min"),
        Trade_Count=("Net P&L USD", "count"),
    ).reset_index()

    daily = daily.sort_values("Date").reset_index(drop=True)
    return daily, trade_pnls, len(exits), len(raw)


daily_data, trade_pnls, exit_count, total_row_count = parse_csv(uploaded_file.getvalue())

st.caption(f"Filtered to **{exit_count}** exit rows out of {total_row_count} total rows (entry rows excluded).")

with st.expander("Parsed Daily P&L Data", expanded=False):
    st.dataframe(
        daily_data.style.format({
            "Daily_PnL": "${:,.2f}",
            "Worst_Adverse_Excursion": "${:,.2f}",
        }),
        use_container_width=True,
    )

# ── Data overview metrics ──
row1_c1, row1_c2, row1_c3 = st.columns(3)
row1_c1.metric("Total Trading Days", len(daily_data))
row1_c2.metric("Total Net P&L", f"${daily_data['Daily_PnL'].sum():,.2f}")
row1_c3.metric("Avg Daily P&L", f"${daily_data['Daily_PnL'].mean():,.2f}")

row2_c1, row2_c2, row2_c3 = st.columns(3)
row2_c1.metric("Total Trades (Exits)", exit_count)
row2_c2.metric("Largest Winning Trade", f"${trade_pnls.max():,.2f}" if len(trade_pnls) else "N/A")
row2_c3.metric("Largest Losing Trade", f"${trade_pnls.min():,.2f}" if len(trade_pnls) else "N/A")

st.divider()

# ──────────────────────────── Monte Carlo ────────────────────────────
def run_simulation(
    daily_pnls: np.ndarray,
    daily_adverse: np.ndarray,
    n_iterations: int,
    start_balance: float,
    max_dd: float,
    win_threshold: float,
    required_wins: int,
) -> dict:
    """Run Monte Carlo simulation and return results."""
    n_days = len(daily_pnls)
    payout_count = 0
    ruin_count = 0
    days_to_payout_list = []

    # Store equity curves for plotting (cap at 500 to save memory)
    max_curves = min(500, n_iterations)
    equity_curves = np.full((max_curves, n_days + 1), np.nan)

    for i in range(n_iterations):
        # Shuffle daily results (pnl and adverse together)
        indices = np.random.permutation(n_days)
        shuffled_pnl = daily_pnls[indices]
        shuffled_adverse = daily_adverse[indices]

        balance = start_balance
        peak = start_balance
        floor = start_balance - max_dd
        winning_days = 0
        outcome = None

        if i < max_curves:
            equity_curves[i, 0] = balance

        for d in range(n_days):
            pnl = shuffled_pnl[d]
            adverse = shuffled_adverse[d]

            # 1. Intraday risk check: did adverse excursion touch the floor?
            intraday_low = balance + adverse
            if intraday_low < floor:
                outcome = "ruin"
                if i < max_curves:
                    equity_curves[i, d + 1] = floor
                break

            # 2. Update balance with daily P&L
            balance += pnl

            # 3. EOD ruin check
            if balance < floor:
                outcome = "ruin"
                if i < max_curves:
                    equity_curves[i, d + 1] = balance
                break

            # 4. Winning day check
            if pnl >= win_threshold:
                winning_days += 1

            # 5. Record equity
            if i < max_curves:
                equity_curves[i, d + 1] = balance

            # 6. Payout eligibility
            if winning_days >= required_wins:
                outcome = "payout"
                break

            # 7. EOD trailing drawdown update
            if balance > peak:
                peak = balance
                floor = peak - max_dd

        if outcome == "payout":
            payout_count += 1
            days_to_payout_list.append(d + 1)
        else:
            ruin_count += 1

    return {
        "payout_count": payout_count,
        "ruin_count": ruin_count,
        "n_iterations": n_iterations,
        "payout_rate": payout_count / n_iterations * 100,
        "ruin_rate": ruin_count / n_iterations * 100,
        "avg_days_to_payout": np.mean(days_to_payout_list) if days_to_payout_list else None,
        "median_days_to_payout": np.median(days_to_payout_list) if days_to_payout_list else None,
        "equity_curves": equity_curves,
        "days_to_payout_list": days_to_payout_list,
    }


# Run button
if st.button("Run Simulation", type="primary", use_container_width=True):

    daily_pnls = daily_data["Daily_PnL"].values.astype(float)
    daily_adverse = daily_data["Worst_Adverse_Excursion"].values.astype(float)

    with st.spinner(f"Running {num_iterations:,} iterations..."):
        results = run_simulation(
            daily_pnls=daily_pnls,
            daily_adverse=daily_adverse,
            n_iterations=num_iterations,
            start_balance=starting_balance,
            max_dd=max_trailing_dd,
            win_threshold=winning_day_threshold,
            required_wins=required_winning_days,
        )

    st.session_state["results"] = results

# ──────────────────────────── Display Results ────────────────────────
if "results" not in st.session_state:
    st.stop()

results = st.session_state["results"]

st.markdown("## Simulation Results")

# Big banners
col_p, col_r = st.columns(2)
with col_p:
    st.markdown(
        f"""<div class="payout-banner">
            <p class="banner-label">Payout Success Rate</p>
            <p class="banner-pct" style="color:#2ea043;">{results['payout_rate']:.1f}%</p>
            <p style="opacity:0.7;">{results['payout_count']:,} / {results['n_iterations']:,} iterations</p>
        </div>""",
        unsafe_allow_html=True,
    )
with col_r:
    st.markdown(
        f"""<div class="ruin-banner">
            <p class="banner-label">Ruin Rate</p>
            <p class="banner-pct" style="color:#da3633;">{results['ruin_rate']:.1f}%</p>
            <p style="opacity:0.7;">{results['ruin_count']:,} / {results['n_iterations']:,} iterations</p>
        </div>""",
        unsafe_allow_html=True,
    )

# Secondary metrics
m1, m2, m3 = st.columns(3)
m1.metric(
    "Avg Days to Payout",
    f"{results['avg_days_to_payout']:.1f}" if results['avg_days_to_payout'] else "N/A",
)
m2.metric(
    "Median Days to Payout",
    f"{results['median_days_to_payout']:.0f}" if results['median_days_to_payout'] else "N/A",
)
m3.metric(
    "Successful Payouts",
    f"{results['payout_count']:,}",
)

st.divider()

# ──────────────────────────── Equity Curves ──────────────────────────
st.markdown("### Sample Equity Curves (100 paths)")

curves = results["equity_curves"]
valid_mask = ~np.isnan(curves[:, 0])
valid_indices = np.where(valid_mask)[0]
sample_size = min(100, len(valid_indices))
sample_indices = np.random.choice(valid_indices, size=sample_size, replace=False)

fig = go.Figure()

for idx in sample_indices:
    curve = curves[idx]
    valid_points = np.where(~np.isnan(curve))[0]
    if len(valid_points) == 0:
        continue
    last_valid = valid_points[-1]
    y = curve[: last_valid + 1]
    x = list(range(len(y)))

    final_val = y[-1]
    color = "rgba(46, 160, 67, 0.25)" if final_val >= starting_balance else "rgba(218, 54, 51, 0.25)"

    fig.add_trace(go.Scatter(
        x=x,
        y=y,
        mode="lines",
        line=dict(width=1, color=color),
        showlegend=False,
        hoverinfo="skip",
    ))

# Drawdown floor reference line (starting floor)
fig.add_hline(
    y=starting_balance - max_trailing_dd,
    line_dash="dash",
    line_color="#da3633",
    annotation_text=f"Initial Floor (${starting_balance - max_trailing_dd:,.0f})",
    annotation_position="bottom right",
)

# Starting balance reference
fig.add_hline(
    y=starting_balance,
    line_dash="dot",
    line_color="#58a6ff",
    annotation_text=f"Start (${starting_balance:,.0f})",
    annotation_position="top right",
)

fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(13,17,23,0.8)",
    xaxis_title="Trading Day",
    yaxis_title="Account Balance ($)",
    height=500,
    margin=dict(l=60, r=30, t=30, b=50),
    yaxis=dict(tickformat="$,.0f"),
)

st.plotly_chart(fig, use_container_width=True)

# ──────────────────── Days-to-Payout Distribution ───────────────────
if results["days_to_payout_list"]:
    st.markdown("### Distribution of Days to Payout Eligibility")

    fig2 = go.Figure()
    fig2.add_trace(go.Histogram(
        x=results["days_to_payout_list"],
        nbinsx=30,
        marker_color="#58a6ff",
        marker_line_color="#1f6feb",
        marker_line_width=1,
        opacity=0.85,
    ))
    fig2.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(13,17,23,0.8)",
        xaxis_title="Days to Reach 5 Winning Days",
        yaxis_title="Frequency",
        height=350,
        margin=dict(l=60, r=30, t=30, b=50),
    )
    st.plotly_chart(fig2, use_container_width=True)

st.divider()
st.caption("This simulator provides estimates based on historical trade data. Past performance is not indicative of future results.")
