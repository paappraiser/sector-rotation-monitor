# Sector Rotation Monitor

A pure-statistics Python package that detects **when** sector rotation is active
and tracks **where** money is flowing across 70 ETFs. No ML, no external API
dependencies — just pandas, numpy, and yfinance.

## Installation

```bash
pip install git+https://github.com/paappraiser/sector-rotation-monitor.git
# or local
pip install -e .
```

## Quick Start

```python
from sector_rotation import RotationMonitor, FlowTracker, download_flow_data

# Download price data for all 70 ETFs
data = download_flow_data()

# Detect IF rotation is active
monitor = RotationMonitor()
rotation = monitor.analyze(data)
print(f"Rotation score: {rotation['rotation_score']:.3f}")
print(f"Alert: {rotation['alert_level']}  |  Active: {rotation['rotation_active']}")

# Track WHERE money is going
tracker = FlowTracker()
flows = tracker.analyze_flows(data)
for f in flows['inflows'][:5]:
    print(f"  {f['ticker']:5s} {f['name']:25s} 21d={f['ret_21d']:+.1f}%")
```

## Daily Run

```bash
python -m sector_rotation.run_daily
```

## How It Works

### RotationMonitor — detects *when* rotation is active

Four statistical signals across 13 core sector ETFs + SPY, each 0-1, averaged
into a composite rotation score:

| Signal | What it measures | Current |
|--------|-----------------|---------|
| Dispersion | Cross-sector return spread (std dev of 63d returns). Above 80th pctl = rotation active | 1.00 (100th pctl) |
| Momentum Deceleration | Are top-4 sectors slowing while bottom-4 catch up? | 0.62 |
| Correlation Breakdown | Avg pairwise sector correlation — low = decoupling = rotation | 0.02 (near zero) |
| Rank Churn | How much the leaderboard shuffles period-to-period | 0.90 (near max) |

Composite: **> 0.65 = HIGH**, **> 0.45 = MEDIUM**, **< 0.45 = LOW**

### FlowTracker — tracks *where* money is flowing

70 ETFs across 10 categories:

- **13 Core Sectors** (XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLB, XLRE, XLU, XLC, SMH, IGV)
- **13 Sub-Sectors** (XBI, IBB, IHI, KBE, KIE, ITA, XHB, ITB, IYW, PAVE, AWAY, PEJ, VNQ)
- **8 Commodities** (GDX, XOP, OIH, COPX, URA, LIT, PICK, WOOD)
- **3 Themes** (TAN, ICLN, GRID)
- **9 AI/Tech** (CHAT, BOTZ, AIQ, CIBR, WCLD, FINX, ARKG, BKCH, QTUM)
- **6 Size/Style** (IWM, IWD, IWF, MDY, SCHD, USMV)
- **5 International** (EEM, EFA, FXI, INDA, EWJ)
- **4 Bonds** (TLT, IEF, HYG, LQD)
- **5 Physical/Defense** (GLD, SLV, USO, AMLP, KRE, PPA)
- **3 Benchmarks** (SPY, QQQ, DIA)

Returns: multi-horizon returns (5d/21d/63d), momentum acceleration,
flow rankings, inflow/outflow groups, and 16 cross-commodity theme groups.

## Why No ML?

Three classifier versions (v1 RF+HGB, v2 with macro factors, v3 63d horizon)
all failed to beat chance out-of-sample (46.3%, 41.7%, 25.0%). Sector price
features alone lack predictive signal for winners. The statistical warning
system detects *actual rotation* in real-time without trying to predict it.

## Requirements

- Python >= 3.9
- pandas, numpy, yfinance
