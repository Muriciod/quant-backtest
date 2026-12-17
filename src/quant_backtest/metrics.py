from decimal import localcontext
from itertools import groupby, pairwise
from math import expm1, isfinite, sqrt

import numpy as np
import pandas as pd

from .engine import BacktestResult
from .execution import ACCOUNTING_CONTEXT, ZERO


Metric = float | int | None
SECONDS_PER_YEAR = 365 * 24 * 60 * 60


def _ratio(numerator: float, denominator: float) -> float | None:
    if denominator == 0:
        return None
    value = numerator / denominator
    return value if isfinite(value) else None


def equity_risk(equity: pd.Series, interval):
    """Mismo riesgo para una cuenta o la suma alineada de cuentas segregadas."""
    with localcontext(ACCOUNTING_CONTEXT):
        drawdown = (1 - equity / equity.cummax()).astype(float).rename("drawdown")
        start, end = equity.iloc[0], equity.iloc[-1]
        returns = np.array([float((current - previous) / previous) for previous, current in pairwise(equity)])
        periods_per_year = SECONDS_PER_YEAR / interval.total_seconds()
        max_drawdown = float(drawdown.max())
        sharpe = sortino = calmar = None
        if len(returns) >= 2:
            annualized_mean = float(returns.mean()) * sqrt(periods_per_year)
            sharpe = _ratio(annualized_mean, float(returns.std(ddof=1)))
            downside = float(np.sqrt(np.mean(np.minimum(returns, 0) ** 2)))
            sortino = _ratio(annualized_mean, downside)
            if max_drawdown:
                try:
                    annualized_return = expm1(float((end / start).ln()) * periods_per_year / len(returns))
                except OverflowError:
                    annualized_return = float("inf")
                calmar = _ratio(annualized_return, max_drawdown)
        return drawdown, max_drawdown, sharpe, sortino, calmar


def calculate_metrics(result: BacktestResult) -> tuple[dict[str, Metric], pd.Series]:
    with localcontext(ACCOUNTING_CONTEXT):
        equity = pd.Series(
            [snapshot.equity for snapshot in result.equity],
            index=pd.Index([snapshot.timestamp for snapshot in result.equity], dtype=object),
            dtype=object,
        )
        drawdown, max_drawdown, sharpe, sortino, calmar = equity_risk(equity, result.interval)
        start, end = equity.iloc[0], equity.iloc[-1]

        fills = [order.fill for order in result.orders if order.fill is not None]
        fees = sum((fill.fee for fill in fills), ZERO)
        slippage = sum((fill.slippage for fill in fills), ZERO)
        net = end - start
        final_snapshot = result.equity[-1]
        trades = [trade.net_pnl for trade in result.trades]
        wins = [pnl for pnl in trades if pnl > 0]
        losses = [pnl for pnl in trades if pnl < 0]
        signs = [(pnl > 0) - (pnl < 0) for pnl in trades]
        streaks = {-1: 0, 0: 0, 1: 0}
        for sign, group in groupby(signs):
            streaks[sign] = max(streaks[sign], sum(1 for _ in group))

        metrics = {
            "capital_initial": float(start),
            "capital_final": float(end),
            "cash_final": float(final_snapshot.cash),
            "net_return": float(net / start),
            "gross_pnl": float(net + fees + slippage),
            "net_pnl": float(net),
            "realized_pnl": float(final_snapshot.realized_pnl),
            "unrealized_pnl": float(final_snapshot.unrealized_pnl),
            "total_trades": len(trades),
            "win_rate": len(wins) / len(trades) if trades else None,
            "profit_factor": float(sum(wins) / -sum(losses)) if losses else None,
            "expectancy": float(sum(trades) / len(trades)) if trades else None,
            "max_drawdown": max_drawdown,
            "sharpe": sharpe,
            "sortino": sortino,
            "calmar": calmar,
            "average_win": float(sum(wins) / len(wins)) if wins else None,
            "average_loss": float(sum(losses) / len(losses)) if losses else None,
            "longest_win_streak": streaks[1],
            "longest_loss_streak": streaks[-1],
            "total_fees": float(fees),
            "total_slippage": float(slippage),
            "total_costs": float(fees + slippage),
            "market_exposure": sum(snapshot.quantity > 0 for snapshot in result.equity[1:]) / (len(equity) - 1),
        }
        return metrics, drawdown
