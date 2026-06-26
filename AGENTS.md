# AGENTS.md — Sector Rotation Monitor

## What This Is

A pure-statistics Python package that detects **when** sector rotation is active
and tracks **where** money is flowing across 70 ETFs. No ML, no external API
dependencies — just pandas, numpy, and yfinance.

## Key Files

### `sector_rotation/`
| File | Purpose |
|------|---------|
| `rotation_monitor.py` | 4 statistical signals: dispersion, momentum deceleration, correlation breakdown, rank churn |
| `flow_tracker.py` | 70-ETF universe: multi-horizon returns, flow rankings, cross-commodity themes, data download |
| `run_daily.py` | CLI entry point: download → analyze → alert → save state |

### Root
| File | Purpose |
|------|---------|
| `setup.py` / `pyproject.toml` | Package build (both kept for compat) |
| `README.md` | Usage docs + signal explanations |

## How to Run

```bash
# Quick analysis
python -m sector_rotation.run_daily

# Install package
pip install -e .
sector-rotation-daily
```

## Common Tasks

- **Add a new ETF**: Add to the appropriate dict in `flow_tracker.py`
- **Tune signal thresholds**: Adjust the score thresholds in `rotation_monitor.py`
- **Change lookback windows**: Pass params to `RotationMonitor(lookback_short=21, lookback_med=63)`
- **Set up cron**: See the loop-engineering skill for automated daily runs

## State

Previous analysis is saved to `~/.hermes/loops/sector-rotation/state.json`.
Alert detection compares current vs previous to detect changes (alert level
shifts, new leaders, trend reversals).
