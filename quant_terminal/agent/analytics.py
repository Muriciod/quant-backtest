"""Estadísticas incrementales de una única sesión, con convenciones de metrics.py."""
from collections import Counter
from decimal import Decimal

from quant_backtest.execution import ZERO


class PerformanceAnalytics:
    def __init__(self, initial):
        self.initial = initial
        self.by_asset = {}
        self.rejections = Counter()
        self.distribution = [0]*5
        self.count = self.minutes = self.wins = self.losses = 0
        self.streak = self.win_streak = self.loss_streak = 0
        self.gains = self.loss = ZERO
        self.curve = []
        self.stride = 1

    def point(self, seq, at, account):
        if seq % self.stride:
            return
        self.curve.append([at, float(account["equity"]), float(account["drawdown"])])
        if len(self.curve) > 1000:
            self.curve = self.curve[::2]
            self.stride *= 2

    def trade(self, trade):
        net = trade["net"]
        self.count += 1
        self.minutes += trade["duration"]
        stats = self.by_asset.setdefault(trade["asset"], {"count": 0, "net": ZERO, "wins": 0})
        stats["count"] += 1
        stats["net"] += net
        stats["wins"] += net > 0
        threshold = self.initial / Decimal(1000)
        band = 0 if net <= -threshold else 1 if net < 0 else 2 if not net else 3 if net < threshold else 4
        self.distribution[band] += 1
        if net > 0:
            self.wins += 1
            self.gains += net
            self.streak = max(0, self.streak)+1
        elif net < 0:
            self.losses += 1
            self.loss += net
            self.streak = min(0, self.streak)-1
        else:
            self.streak = 0
        self.win_streak = max(self.win_streak, self.streak)
        self.loss_streak = max(self.loss_streak, -self.streak)

    def summary(self):
        n = self.count
        return dict(win_rate=self.wins/n if n else None, mean_duration=self.minutes/n if n else None,
                    profit_factor=float(self.gains/-self.loss) if self.losses else None,
                    expectancy=float((self.gains+self.loss)/n) if n else None,
                    average_win=float(self.gains/self.wins) if self.wins else None,
                    average_loss=float(self.loss/self.losses) if self.losses else None,
                    win_streak=self.win_streak, loss_streak=self.loss_streak,
                    by_asset={k: v.copy() for k, v in self.by_asset.items()},
                    distribution=self.distribution.copy(), rejections=dict(self.rejections))
