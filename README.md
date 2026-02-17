# Payout Passer

Monte Carlo simulation tool that estimates your probability of reaching payout on a **Topstep 50k Express Funded Account (XFA)** using TradingView backtest results.

Upload your backtest CSV, run thousands of randomized simulations, and see whether your strategy is statistically likely to survive the drawdown rules and reach payout eligibility.

---

### Data Overview
![Data Overview](screenshots/01_data_overview.png)

### Simulation Results
![Simulation Results](screenshots/02_simulation_results.png)

### Equity Curves
![Equity Curves](screenshots/03_equity_curves.png)

### Payout Distribution
![Payout Distribution](screenshots/04_payout_distribution.png)

---

## Features

- **CSV Import** — Drag-and-drop your TradingView strategy backtest export
- **Monte Carlo Engine** — Shuffles your daily P&L results up to 100,000 times
- **EOD Trailing Drawdown** — Models Topstep's end-of-day trailing drawdown rules
- **Intraday Risk Check** — Uses adverse excursion data to detect mid-session blowups
- **Payout vs. Ruin Rates** — Percentage breakdown of simulation outcomes
- **Equity Curve Visualization** — 100 random sample paths plotted with Plotly
- **Trade Statistics** — Largest winning trade, largest losing trade, average daily P&L
- **Days-to-Payout Distribution** — How many trading days it typically takes to become eligible

## Topstep 50k XFA Rules Modeled

| Rule | Value |
|---|---|
| Starting Balance | $50,000 |
| Max Trailing Drawdown | $2,000 |
| Drawdown Type | End-of-Day (EOD) Trailing |
| Payout Requirement | 5 winning days of >= $200 |
| Goal | Reach payout before hitting the drawdown floor |

## Quick Start

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/Payout-Passer.git
cd Payout-Passer
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the app

```bash
python -m streamlit run PayoutPasser.py
```

The app will open in your browser at `http://localhost:8501`.

### 4. Upload your CSV

Use the file uploader to load your TradingView backtest export. A `sample_data.csv` is included if you want to try it out immediately.

## CSV Format

Your TradingView export should contain these columns:

```
Trade #, Type, Date and time, Signal, Price USD, Position size (qty),
Position size (value), Net P&L USD, Net P&L %, Favorable excursion USD,
Favorable excursion %, Adverse excursion USD, Adverse excursion %,
Cumulative P&L USD, Cumulative P&L %
```

**Required columns:** `Type`, `Date and time`, `Net P&L USD`, `Adverse excursion USD`

> **Note:** TradingView exports two rows per trade (Entry + Exit). The parser automatically filters to Exit rows only so P&L is not double-counted.

## How It Works

1. **Parse** — Trades are filtered to exits only, then grouped by date to calculate daily P&L and worst intraday adverse excursion
2. **Shuffle** — The list of daily results is randomly reordered N times
3. **Simulate** — Each shuffled sequence is walked through day-by-day:
   - Check if intraday adverse excursion touches the drawdown floor (ruin)
   - Update balance with daily P&L
   - Check if EOD balance falls below the floor (ruin)
   - Count winning days (>= $200)
   - If 5 winning days reached, mark as payout eligible
   - Trail the drawdown floor up when a new EOD equity peak is set
4. **Report** — Aggregate results across all iterations

## Project Structure

```
Payout-Passer/
├── .streamlit/
│   └── config.toml        # Dark theme + server config
├── screenshots/            # App screenshots for README
├── PayoutPasser.py         # Main Streamlit application
├── sample_data.csv         # Sample TradingView export for testing
├── requirements.txt        # Python dependencies
├── LICENSE                 # MIT License
└── README.md
```

## Tech Stack

- [Streamlit](https://streamlit.io/) — Web UI framework
- [Pandas](https://pandas.pydata.org/) — Data processing
- [NumPy](https://numpy.org/) — Simulation engine
- [Plotly](https://plotly.com/) — Interactive charts

## Disclaimer

This simulator provides estimates based on historical backtest data. Past performance is not indicative of future results. Use this tool for educational and analytical purposes only.

