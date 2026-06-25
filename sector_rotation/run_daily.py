#!/usr/bin/env python3
"""
run_daily.py — Standalone entry point for the Sector Rotation package.

Workflow:
  1. Download data once (core sectors + benchmarks + expanded ETF universe)
  2. Run RotationMonitor.analyze()   -> 4 rotation signals
  3. Run FlowTracker.analyze_flows() -> 40 ETF flow rankings
  4. Print summary to stdout (cron-compatible)
  5. Exit 0 on success

Usage:
  python -m sector_rotation.run_daily
  python sector_rotation/run_daily.py
"""

import json
import sys
import warnings
from datetime import datetime

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')

from .rotation_monitor import (
    RotationMonitor,
    detect_rotation_alerts,
    ALL_DATA_TICKERS,
)
from .flow_tracker import FlowTracker, ALL_ETF_TICKERS


def run() -> int:
    """Main daily execution. Returns exit code (0 = success)."""

    print("=" * 72)
    print("SECTOR ROTATION — DAILY ANALYSIS")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 72)

    # --- Step 1: Download data ---
    import yfinance as yf

    all_tickers = sorted(set(ALL_DATA_TICKERS + ALL_ETF_TICKERS))
    print(f"\n[1/4] Downloading {len(all_tickers)} tickers...")

    raw = yf.download(
        list(all_tickers),
        start='2020-01-01',
        progress=False,
        auto_adjust=True,
    )

    data = {}
    for tkr in all_tickers:
        try:
            close = raw['Close'][tkr]
            df = pd.DataFrame({'close': close}).dropna()
            if len(df) > 60:
                data[tkr] = df
        except Exception:
            pass

    print(f"      Downloaded data for {len(data)} tickers")

    # --- Step 2: Rotation Monitor ---
    print("\n[2/4] Computing rotation signals...")
    monitor = RotationMonitor()
    rotation = monitor.analyze(data)

    print(f"      SPY: ${rotation['spy_price']}")
    print(f"      Rotation Score: {rotation['rotation_score']:.3f}  |  "
          f"Alert: {rotation['alert_level']}")
    print(f"      Dispersion: {rotation['dispersion_pctile']:.0f}th pctl  |  "
          f"Rotation Active: {'YES' if rotation['rotation_active'] else 'NO'}")
    print(f"      Cross-Correlation: {rotation['avg_cross_correlation']:.3f}  |  "
          f"Rank Churn: {rotation['avg_rank_churn']:.2f}")

    print("\n      Signal Breakdown:")
    for name, val in rotation['signals'].items():
        bar = '█' * int(val * 20) + '░' * (20 - int(val * 20))
        print(f"        {name:<20s} {val:.2f}  {bar}")

    print(f"\n      Sector Leaderboard (63d momentum):")
    print(f"        {'#':<3} {'TKR':<6} {'Sector':<28} {'63d':<8} {'21d':<8} {'Trend':<14}")
    print(f"        {'─' * 70}")
    for i, sec in enumerate(rotation['sectors']):
        print(
            f"        {i+1:<3} {sec['ticker']:<6} {sec['sector']:<28} "
            f"{sec['mom_63d']:>+6.2f}% {sec['mom_21d']:>+6.2f}% "
            f"{sec['trend_dir']:<12}"
        )

    # --- Step 3: Flow Tracker ---
    print("\n[3/4] Analyzing ETF flows (40 universe)...")
    tracker = FlowTracker()
    flows = tracker.analyze_flows(data)

    print(f"      ETFs analyzed: {flows['etf_count']}")
    print(f"\n      INFLOWS (top 21d momentum):")
    for f in flows['inflows'][:8]:
        print(
            f"        {f['rank']:2d}. {f['ticker']:5s} {f['name']:25s}  "
            f"21d={f['ret_21d']:>+6.1f}%  accel={f['mom_accel']:>+5.1f}%  "
            f"{f['accel_dir']}"
        )

    print(f"\n      OUTFLOWS (bottom 21d momentum):")
    for f in flows['outflows'][-8:]:
        print(
            f"        {f['rank']:2d}. {f['ticker']:5s} {f['name']:25s}  "
            f"21d={f['ret_21d']:>+6.1f}%  accel={f['mom_accel']:>+5.1f}%  "
            f"{f['accel_dir']}"
        )

    if flows['theme_flows']:
        print(f"\n      CROSS-COMMODITY THEMES:")
        for theme, info in flows['theme_flows'].items():
            print(
                f"        {theme:<24s}  avg21d={info['avg_21d_return']:>+5.1f}%  "
                f"accel={info['avg_mom_accel']:>+5.1f}%  "
                f"{info['direction']}/{info['accel_dir']}"
            )

    accel = flows.get('acceleration_signals', {})
    if accel.get('accelerating'):
        print(f"\n      ACCELERATING:")
        for a in accel['accelerating'][:5]:
            print(f"        {a['ticker']:5s} {a['name']:25s}  accel={a['mom_accel']:>+5.1f}%")
    if accel.get('decelerating'):
        print(f"\n      DECELERATING:")
        for a in accel['decelerating'][:5]:
            print(f"        {a['ticker']:5s} {a['name']:25s}  accel={a['mom_accel']:>+5.1f}%")

    # --- Step 4: Alerts ---
    print("\n[4/4] Alert detection...")

    # Load previous state if available (optional, for alert diffing)
    state_file = None
    try:
        from pathlib import Path
        state_file = Path.home() / '.hermes' / 'loops' / 'sector-rotation' / 'state.json'
        if state_file.exists():
            previous = json.loads(state_file.read_text())
            previous_rotation = previous.get('last_rotation', previous)
        else:
            previous_rotation = {}
    except Exception:
        previous_rotation = {}

    alerts = detect_rotation_alerts(rotation, previous_rotation)

    if alerts:
        sev = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0, 'INFO': 0}
        for a in alerts:
            if a['severity'] in sev:
                sev[a['severity']] += 1
        print(f"\n      {len(alerts)} Alert(s) "
              f"[H:{sev['HIGH']} M:{sev['MEDIUM']} L:{sev['LOW']}]:")
        for a in alerts[-10:]:
            print(f"        [{a['severity']:6s}] {a['message']}")
    else:
        print(f"\n      No new alerts")

    # Save state if path is available
    if state_file:
        try:
            state_file.parent.mkdir(parents=True, exist_ok=True)
            state = {
                'updated_at': datetime.now().isoformat(),
                'last_rotation': rotation,
                'last_flows': flows,
                'alerts': alerts,
            }
            state_file.write_text(json.dumps(state, indent=2, default=str))
            print(f"\n      State saved to {state_file}")
        except Exception:
            pass  # State saving is optional, not critical

    # --- Final summary ---
    print("\n" + "=" * 72)
    print("DAILY ANALYSIS COMPLETE")
    print(f"  Score: {rotation['rotation_score']:.3f}  |  "
          f"Alert: {rotation['alert_level']}  |  "
          f"Active: {'YES' if rotation['rotation_active'] else 'NO'}")
    print(f"  ETFs: {flows['etf_count']}  |  Alerts: {len(alerts)}")
    print("=" * 72)

    return 0


def main():
    """Entry point for CLI / cron."""
    try:
        code = run()
        sys.exit(code)
    except Exception as e:
        print(f"FATAL: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
