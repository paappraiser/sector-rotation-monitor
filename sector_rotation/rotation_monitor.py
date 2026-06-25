#!/usr/bin/env python3
"""
rotation_monitor.py — Refactored Rotation Early Warning System

Tracks 4 rotation signals in real-time. Does NOT predict winners — it detects
WHEN rotation is active and WHO is gaining/losing momentum.

Signals:
1. DISPERSION     — cross-sector return dispersion (spike = rotation active)
2. MOMENTUM_DECEL — leader momentum deceleration + laggard acceleration
3. CORRELATION_BREAKDOWN — sector-SPY correlation matrix shifts
4. RANK_CHURN     — leaderboard turnover rate

All print/output is handled in run_daily.py; this module is pure logic.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional

# ---------------------------------------------------------------------------
# Sector ETF mappings
# ---------------------------------------------------------------------------

SECTORS = {
    'XLK': 'Technology',
    'XLF': 'Financials',
    'XLE': 'Energy',
    'XLV': 'Healthcare',
    'XLI': 'Industrials',
    'XLY': 'Consumer Discretionary',
    'XLP': 'Consumer Staples',
    'XLB': 'Materials',
    'XLRE': 'Real Estate',
    'XLU': 'Utilities',
    'XLC': 'Communication Services',
    'SMH': 'Semiconductors',
    'IGV': 'Software',
}

ALL_TICKERS = list(SECTORS.keys())
BENCHMARK = 'SPY'
ALL_DATA_TICKERS = ALL_TICKERS + [BENCHMARK]


class RotationMonitor:
    """
    Tracks rotation signals daily. No ML — purely statistical.
    Each signal produces a 0-1 score. Aggregated into a Rotation Alert Level.
    """

    def __init__(
        self,
        lookback_short: int = 21,
        lookback_med: int = 63,
        lookback_long: int = 126,
    ):
        self.lb_short = lookback_short
        self.lb_med = lookback_med
        self.lb_long = lookback_long

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """
        Compute all rotation signals from price data.

        Parameters
        ----------
        data : dict
            ``{ticker: DataFrame}`` where each DataFrame has a ``close`` column.

        Returns
        -------
        dict
            Full rotation report including ``rotation_score``, ``alert_level``,
            per-sector breakdown, and signal details.
        """
        return self.compute_signals(data)

    def compute_signals(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """
        Backward-compatible alias for :meth:`analyze`.
        """
        # Build aligned sector return matrix
        spy = data[BENCHMARK]['close'].squeeze()
        dates = spy.index
        all_sectors = [s for s in ALL_TICKERS if s in data]

        # 63-day returns matrix
        ret_matrix = pd.DataFrame(index=dates, columns=all_sectors)
        for sec in all_sectors:
            s = data[sec]['close'].squeeze()
            ret_matrix[sec] = s.reindex(dates).pct_change(self.lb_med) * 100

        # 21-day returns for short-term signals
        ret_short = pd.DataFrame(index=dates, columns=all_sectors)
        for sec in all_sectors:
            s = data[sec]['close'].squeeze()
            ret_short[sec] = s.reindex(dates).pct_change(self.lb_short) * 100

        # --- Signal 1: DISPERSION ---
        dispersion = ret_matrix.std(axis=1)
        disp_latest = float(dispersion.dropna().iloc[-1])
        disp_hist = dispersion.dropna()
        disp_percentile = float(
            (disp_latest > disp_hist.values).mean() * 100
        ) if len(disp_hist) > 100 else 50.0
        disp_score = min(disp_percentile / 80.0, 1.0)
        rotation_active = disp_percentile > 80

        # --- Signal 2: MOMENTUM DECELERATION ---
        rel_short = ret_short.dropna().iloc[-1]
        rel_med = ret_matrix.dropna().iloc[-1]
        sorted_63d = rel_med.sort_values(ascending=False)
        leaders_63d = sorted_63d.index[:4].tolist()
        laggards_63d = sorted_63d.index[-4:].tolist()

        leader_decel = 0
        for sec in leaders_63d:
            if sec in rel_short and sec in rel_med:
                if rel_short[sec] < rel_med[sec]:
                    leader_decel += 1
        laggard_accel = 0
        for sec in laggards_63d:
            if sec in rel_short and sec in rel_med:
                if rel_short[sec] > rel_med[sec]:
                    laggard_accel += 1
        decel_score = (leader_decel + laggard_accel) / 8.0

        # --- Signal 3: CORRELATION BREAKDOWN ---
        returns_21d = ret_short.dropna()
        if len(returns_21d) >= self.lb_short:
            corr_matrix = returns_21d.iloc[-self.lb_short:].corr()
            n = len(corr_matrix)
            triu = np.triu_indices(n, 1)
            avg_corr = float(np.mean(corr_matrix.values[triu]))
            corr_hist = []
            for i in range(
                max(0, len(returns_21d) - self.lb_long),
                len(returns_21d) - self.lb_short,
            ):
                cm = returns_21d.iloc[i : i + self.lb_short].corr().values
                corr_hist.append(np.mean(cm[triu]))
            corr_hist = np.array(corr_hist)
            if len(corr_hist) > 20:
                corr_percentile = float((avg_corr < corr_hist).mean() * 100)
                corr_score = min((100 - corr_percentile) / 80.0, 1.0)
            else:
                corr_score = 0.5
        else:
            avg_corr = 0.5
            corr_score = 0.5

        # --- Signal 4: RANK CHURN ---
        churn_values = []
        for offset in range(
            self.lb_short, min(self.lb_short + 5, len(ret_matrix))
        ):
            if len(ret_matrix) > offset + 1:
                prev = ret_matrix.iloc[-offset - 1]
                curr = ret_matrix.iloc[-1]
                prev_rank = prev.rank(ascending=False)
                curr_rank = curr.rank(ascending=False)
                rank_chg = (prev_rank - curr_rank).abs().mean()
                churn_values.append(rank_chg)
        avg_churn = float(np.mean(churn_values)) if churn_values else 0.0
        churn_score = min(avg_churn / 4.0, 1.0)

        # --- Aggregate: Rotation Alert Level ---
        signals = {
            'dispersion_score': round(disp_score, 3),
            'deceleration_score': round(decel_score, 3),
            'correlation_score': round(corr_score, 3),
            'churn_score': round(churn_score, 3),
        }
        rotation_score = float(np.mean([disp_score, decel_score, corr_score, churn_score]))

        if rotation_score > 0.65:
            alert = 'HIGH'
        elif rotation_score > 0.45:
            alert = 'MEDIUM'
        else:
            alert = 'LOW'

        # --- Sector-level breakdown ---
        sector_status = []
        for sec in all_sectors:
            sec_ret_63d = rel_med.get(sec, 0)
            sec_ret_21d = rel_short.get(sec, 0)
            mom_trend = float(sec_ret_21d - sec_ret_63d)
            sector_status.append({
                'ticker': sec,
                'sector': SECTORS.get(sec, sec),
                'mom_63d': round(float(sec_ret_63d), 2),
                'mom_21d': round(float(sec_ret_21d), 2),
                'mom_trend': round(mom_trend, 2),
                'trend_dir': 'ACCELERATING' if mom_trend > 0 else 'DECELERATING',
                'in_top4': sec in leaders_63d,
                'in_bottom4': sec in laggards_63d,
            })

        sector_status.sort(key=lambda x: x['mom_63d'], reverse=True)

        return {
            'date': str(dates[-1])[:10],
            'spy_price': round(float(spy.iloc[-1]), 2),
            'rotation_score': round(rotation_score, 3),
            'alert_level': alert,
            'rotation_active': rotation_active,
            'dispersion_pctile': round(disp_percentile, 1),
            'avg_cross_correlation': round(float(avg_corr), 3),
            'avg_rank_churn': round(avg_churn, 2),
            'signals': signals,
            'sectors': sector_status,
            'leaders_63d': leaders_63d,
            'laggards_63d': laggards_63d,
        }


# ---------------------------------------------------------------------------
# Alert detection (comparative)
# ---------------------------------------------------------------------------

def detect_rotation_alerts(
    current: Dict[str, Any],
    previous: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Compare current state to previous to detect changes."""
    alerts: List[Dict[str, Any]] = []

    if not previous or 'alert_level' not in previous:
        alerts.append({
            'type': 'INIT',
            'message': 'Rotation monitoring started',
            'severity': 'INFO',
        })
        return alerts

    # Alert level change
    if current['alert_level'] != previous.get('alert_level'):
        direction = (
            'INCREASING'
            if current['rotation_score'] > previous.get('rotation_score', 0)
            else 'DECREASING'
        )
        alerts.append({
            'type': 'ALERT_CHANGE',
            'severity': current['alert_level'],
            'message': (
                f"Rotation alert level changed from "
                f"{previous.get('alert_level')} to {current['alert_level']} "
                f"({direction})"
            ),
            'score': current['rotation_score'],
        })

    # Sector leadership changes
    prev_leaders = set(previous.get('leaders_63d', []))
    curr_leaders = set(current.get('leaders_63d', []))
    new_leaders = curr_leaders - prev_leaders
    dropped = prev_leaders - curr_leaders
    for tkr in new_leaders:
        alerts.append({
            'type': 'NEW_LEADER',
            'severity': 'MEDIUM',
            'message': f"{SECTORS.get(tkr, tkr)} ({tkr}) entered top-4 leaders",
        })
    for tkr in dropped:
        alerts.append({
            'type': 'DROPPED_LEADER',
            'severity': 'MEDIUM',
            'message': f"{SECTORS.get(tkr, tkr)} ({tkr}) dropped out of top-4 leaders",
        })

    # Sector acceleration alerts
    prev_sectors = {s['ticker']: s for s in previous.get('sectors', [])}
    for sec in current.get('sectors', []):
        prev = prev_sectors.get(sec['ticker'])
        if prev and sec['trend_dir'] != prev.get('trend_dir'):
            severity = (
                'HIGH'
                if abs(sec.get('mom_trend', 0) or 0) > 5
                else 'MEDIUM'
            )
            alerts.append({
                'type': 'TREND_REVERSAL',
                'severity': severity,
                'message': (
                    f"{sec['sector']} ({sec['ticker']}) trend reversed: "
                    f"{prev.get('trend_dir', '?')} → {sec['trend_dir']} "
                    f"({sec['mom_trend']:+.1f}%)"
                ),
            })

    # Rotation active/inactive
    if current.get('rotation_active') and not previous.get('rotation_active'):
        alerts.append({
            'type': 'ROTATION_START',
            'severity': 'HIGH',
            'message': (
                f"Sector rotation detected! Dispersion at "
                f"{current['dispersion_pctile']:.0f}th percentile"
            ),
        })

    return alerts
