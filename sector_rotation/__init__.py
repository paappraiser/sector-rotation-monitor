"""
sector_rotation — Sector Rotation Early Warning & Flow Tracking Package

Detects WHEN sector rotation is active and WHERE money is flowing.
Pure statistics + price data. No ML, no external API dependencies.

Components:
    RotationMonitor  — 4 statistical rotation signals (dispersion, decel, corr, churn)
    FlowTracker      — 40-ETF universe momentum/flow analysis with cross-commodity themes
"""

from .rotation_monitor import RotationMonitor, SECTORS, ALL_TICKERS, BENCHMARK, detect_rotation_alerts
from .flow_tracker import FlowTracker, ETF_UNIVERSE, download_flow_data

__all__ = [
    "RotationMonitor",
    "FlowTracker",
    "SECTORS",
    "ALL_TICKERS",
    "BENCHMARK",
    "ETF_UNIVERSE",
    "detect_rotation_alerts",
    "download_flow_data",
]

__version__ = "2.0.0"
