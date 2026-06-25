#!/usr/bin/env python3
"""
flow_tracker.py — Expanded 35+ ETF Flow Tracking

Answers the question: WHERE is money going RIGHT NOW?

Downloads the full ETF universe, computes multi-horizon returns,
momentum acceleration, and flow rankings.  Detects cross-commodity
themes and groups inflows / outflows.

Pure logic — no print statements.  Output lives in run_daily.py.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional

# ---------------------------------------------------------------------------
# ETF Universe — 35+ tickers
# ---------------------------------------------------------------------------

CORE_SECTORS = {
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

SUB_SECTOR_ETFS = {
    'XBI': 'Biotech',
    'IBB': 'Large Biotech',
    'IHI': 'Medical Devices',
    'KBE': 'Banks',
    'KIE': 'Insurance',
    'ITA': 'Aerospace & Defense',
    'XHB': 'Homebuilders',
    'ITB': 'Home Construction',
    'IYW': 'US Technology',
    'PAVE': 'Infrastructure',
    'AWAY': 'Travel',
    'PEJ': 'Leisure',
    'VNQ': 'REITs',
}

COMMODITY_ETFS = {
    'GDX': 'Gold Miners',
    'XOP': 'Oil & Gas Explorers',
    'OIH': 'Oil Services',
    'COPX': 'Copper',
    'URA': 'Uranium',
    'LIT': 'Lithium',
    'PICK': 'Steel & Mining',
    'WOOD': 'Timber',
}

THEME_ETFS = {
    'TAN': 'Solar',
    'ICLN': 'Clean Energy',
    'GRID': 'Smart Grid',
}

AI_TECH_ETFS = {
    'CHAT': 'Generative AI',
    'BOTZ': 'Robotics & AI',
    'AIQ': 'Broad AI & Tech',
    'CIBR': 'Cybersecurity',
    'WCLD': 'Cloud Computing',
    'FINX': 'Fintech',
    'ARKG': 'Genomics',
    'BKCH': 'Blockchain',
    'QTUM': 'Quantum Computing',
}

SIZE_STYLE_ETFS = {
    'IWM': 'Small Cap',
    'IWD': 'Small Value',
    'IWF': 'Large Growth',
    'MDY': 'Mid Cap',
    'SCHD': 'Dividend Growth',
    'USMV': 'Min Volatility',
}

INTERNATIONAL_ETFS = {
    'EEM': 'Emerging Markets',
    'EFA': 'Developed Markets',
    'FXI': 'China',
    'INDA': 'India',
    'EWJ': 'Japan',
}

BOND_ETFS = {
    'TLT': '20+Y Treasury',
    'IEF': '7-10Y Treasury',
    'HYG': 'High Yield Bonds',
    'LQD': 'Investment Grade Bonds',
}

COMMODITY_PHYSICAL_ETFS = {
    'GLD': 'Gold',
    'SLV': 'Silver',
    'USO': 'Crude Oil',
    'AMLP': 'MLP/Pipelines',
    'KRE': 'Regional Banks',
    'PPA': 'Defense',
}

BENCHMARKS = {
    'SPY': 'S&P 500',
    'QQQ': 'Nasdaq 100',
    'DIA': 'Dow Jones',
}

# Merged universe (de-duplicated)
ETF_UNIVERSE: Dict[str, str] = {}
for _group in (
    CORE_SECTORS, SUB_SECTOR_ETFS, COMMODITY_ETFS, THEME_ETFS,
    AI_TECH_ETFS, SIZE_STYLE_ETFS, INTERNATIONAL_ETFS, BOND_ETFS,
    COMMODITY_PHYSICAL_ETFS, BENCHMARKS,
):
    ETF_UNIVERSE.update(_group)

ALL_ETF_TICKERS = sorted(set(ETF_UNIVERSE.keys()))

# ---------------------------------------------------------------------------
# Cross-commodity theme groups
# ---------------------------------------------------------------------------

THEME_GROUPS = {
    'energy_complex': ['XLE', 'XOP', 'OIH', 'USO'],
    'materials_complex': ['XLB', 'COPX', 'PICK', 'WOOD', 'GDX', 'GLD', 'SLV'],
    'tech_complex': ['XLK', 'SMH', 'IGV', 'IYW'],
    'ai_complex': ['CHAT', 'BOTZ', 'AIQ', 'CIBR', 'WCLD', 'QTUM'],
    'finance_complex': ['XLF', 'KBE', 'KIE', 'KRE', 'FINX'],
    'health_complex': ['XLV', 'XBI', 'IBB', 'IHI', 'ARKG'],
    'real_estate_complex': ['XLRE', 'VNQ', 'XHB', 'ITB'],
    'clean_energy_theme': ['TAN', 'ICLN', 'GRID', 'LIT', 'URA'],
    'consumer_complex': ['XLY', 'XLP', 'AWAY', 'PEJ'],
    'defense_complex': ['ITA', 'PPA'],
    'international_emerging': ['EEM', 'FXI', 'INDA'],
    'international_developed': ['EFA', 'EWJ'],
    'bonds_rates': ['TLT', 'IEF', 'HYG', 'LQD'],
    'size_style': ['IWM', 'IWD', 'IWF', 'MDY', 'SCHD', 'USMV'],
    'blockchain_crypto': ['BKCH'],
    'mlp_pipelines': ['AMLP'],
}


class FlowTracker:
    """
    Tracks WHERE money is flowing across 35+ ETFs.

    Computes multi-horizon returns, momentum acceleration, flow rankings,
    and cross-commodity theme flows.
    """

    def __init__(
        self,
        short_window: int = 5,
        medium_window: int = 21,
        long_window: int = 63,
        inflow_count: int = 8,
        outflow_count: int = 8,
    ):
        self.short_window = short_window
        self.medium_window = medium_window
        self.long_window = long_window
        self.inflow_count = inflow_count
        self.outflow_count = outflow_count

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze_flows(
        self,
        data: Dict[str, pd.DataFrame],
    ) -> Dict[str, Any]:
        """
        Full flow analysis from price data.

        Parameters
        ----------
        data : dict
            ``{ticker: DataFrame}`` with a ``close`` column per ticker.

        Returns
        -------
        dict
            Keys: ``flow_rankings``, ``inflows``, ``outflows``,
            ``theme_flows``, ``acceleration_signals``, ``date``.
        """
        available = [t for t in ALL_ETF_TICKERS if t in data]
        if not available:
            return self._empty_result()

        # Build return series
        ret_5d, ret_21d, ret_63d = {}, {}, {}
        for tkr in available:
            close = data[tkr]['close'].squeeze()
            ret_5d[tkr]  = close.pct_change(self.short_window).iloc[-1] * 100
            ret_21d[tkr] = close.pct_change(self.medium_window).iloc[-1] * 100
            ret_63d[tkr] = close.pct_change(self.long_window).iloc[-1] * 100

        # Momentum acceleration: 21d minus annualised 63d
        mom_accel = {}
        for tkr in available:
            normalised_63d = ret_63d[tkr] * (self.medium_window / self.long_window)
            mom_accel[tkr] = ret_21d[tkr] - normalised_63d

        # Flow rank: sort by 21d momentum (where money is going NOW)
        flow_rankings = sorted(
            available,
            key=lambda t: ret_21d.get(t, -999),
            reverse=True,
        )

        # Build ranking list
        ranking_list = []
        for rank, tkr in enumerate(flow_rankings, 1):
            ranking_list.append({
                'rank': rank,
                'ticker': tkr,
                'name': ETF_UNIVERSE.get(tkr, tkr),
                'ret_5d': round(float(ret_5d.get(tkr, 0)), 2),
                'ret_21d': round(float(ret_21d.get(tkr, 0)), 2),
                'ret_63d': round(float(ret_63d.get(tkr, 0)), 2),
                'mom_accel': round(float(mom_accel.get(tkr, 0)), 2),
                'accel_dir': (
                    'ACCELERATING'
                    if mom_accel.get(tkr, 0) > 0
                    else 'DECELERATING'
                ),
            })

        # Inflows (top 21d) and outflows (bottom 21d)
        inflows = ranking_list[: self.inflow_count]
        outflows = ranking_list[-self.outflow_count:]

        # Acceleration signals: top 5 accelerating + top 5 decelerating
        accel_sorted = sorted(
            available,
            key=lambda t: mom_accel.get(t, -999),
            reverse=True,
        )
        acceleration_signals = {
            'accelerating': [
                {
                    'ticker': t,
                    'name': ETF_UNIVERSE.get(t, t),
                    'mom_accel': round(float(mom_accel.get(t, 0)), 2),
                }
                for t in accel_sorted[:5]
            ],
            'decelerating': [
                {
                    'ticker': t,
                    'name': ETF_UNIVERSE.get(t, t),
                    'mom_accel': round(float(mom_accel.get(t, 0)), 2),
                }
                for t in accel_sorted[-5:]
            ],
        }

        # Cross-commodity theme flows
        theme_flows = {}
        for theme_name, tickers in THEME_GROUPS.items():
            theme_returns = []
            theme_accels = []
            members_present = []
            for t in tickers:
                if t in available:
                    theme_returns.append(ret_21d.get(t, 0))
                    theme_accels.append(mom_accel.get(t, 0))
                    members_present.append(t)
            if theme_returns:
                theme_flows[theme_name] = {
                    'avg_21d_return': round(float(np.mean(theme_returns)), 2),
                    'avg_mom_accel': round(float(np.mean(theme_accels)), 2),
                    'direction': (
                        'INFLOW'
                        if np.mean(theme_returns) > 0
                        else 'OUTFLOW'
                    ),
                    'accel_dir': (
                        'ACCELERATING'
                        if np.mean(theme_accels) > 0
                        else 'DECELERATING'
                    ),
                    'members': members_present,
                    'member_count': len(members_present),
                }

        # Sort theme flows by avg 21d return
        theme_flows = dict(
            sorted(
                theme_flows.items(),
                key=lambda kv: kv[1]['avg_21d_return'],
                reverse=True,
            )
        )

        # Date of latest observation
        sample_tkr = available[0]
        date_str = str(data[sample_tkr]['close'].index[-1])[:10]

        return {
            'date': date_str,
            'etf_count': len(available),
            'flow_rankings': ranking_list,
            'inflows': inflows,
            'outflows': outflows,
            'theme_flows': theme_flows,
            'acceleration_signals': acceleration_signals,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _empty_result() -> Dict[str, Any]:
        return {
            'date': '',
            'etf_count': 0,
            'flow_rankings': [],
            'inflows': [],
            'outflows': [],
            'theme_flows': {},
            'acceleration_signals': {
                'accelerating': [],
                'decelerating': [],
            },
        }


# ---------------------------------------------------------------------------
# Data download helper
# ---------------------------------------------------------------------------

def download_flow_data(
    tickers: Optional[List[str]] = None,
    start: str = '2020-01-01',
) -> Dict[str, pd.DataFrame]:
    """
    Download price data for the ETF universe via yfinance.

    Handles yfinance MultiIndex columns (auto_adjust=True) and missing
    tickers gracefully.

    Returns
    -------
    dict
        ``{ticker: DataFrame}`` with a ``close`` column.
    """
    import yfinance as yf

    if tickers is None:
        tickers = ALL_ETF_TICKERS

    raw = yf.download(tickers, start=start, progress=False, auto_adjust=True)

    data: Dict[str, pd.DataFrame] = {}
    for tkr in tickers:
        try:
            # yfinance auto_adjust=True gives MultiIndex columns: raw['Close'][tkr]
            close = raw['Close'][tkr]
            df = pd.DataFrame({'close': close}).dropna()
            if len(df) > 60:
                data[tkr] = df
        except Exception:
            # Some tickers may not have data; skip silently
            pass

    return data
