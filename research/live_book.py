"""Adaptación de U/u/pu de USDⓈ-M al motor L2 histórico."""
from collections import Counter, defaultdict
from decimal import Decimal as D

from quant_backtest.l2 import Book, SECOND
from research.pilot_0170 import WIDTH

WIDTHS = {**WIDTH, "NEARUSDT": D(".001"), "AVAXUSDT": D(".001"), "LINKUSDT": D(".001")}


def levels(msg, snapshot=False):
    for side, key in zip(("bid", "ask"), ("bids","asks") if snapshot else ("b","a")):
        previous = None
        for price, size in msg[key]:
            p, q = D(price), D(size)
            if snapshot and (q <= 0 or (previous is not None and
                    (p >= previous if side == "bid" else p <= previous))):
                raise ValueError("Snapshot desordenado o vacío")
            previous = p
            yield side, p, q


class Sync:
    def __init__(self):
        self.book = Book(snapshot_limit=1000)
        self.pending = []
        self.anchor = self.last = None
        self.duplicates = 0
        self.previous = None

    @property
    def ready(self):
        return self.last is not None

    def snapshot(self, t, msg):
        anchor = msg["lastUpdateId"]
        if type(anchor) is not int or anchor <= 0 or self.anchor is not None:
            raise ValueError("Identificador de snapshot inválido")
        self.book.apply(t, msg["E"]*1000, True, list(levels(msg, True)))
        if not self.book.top():
            raise ValueError("Snapshot sin puntas válidas")
        self.anchor = anchor
        # Todo el búfer se vuelve observable junto con el snapshot.
        try:
            changes = []
            for event in self.pending:
                if self.accept(event):
                    changes.extend(levels(event))
            self.pending.clear()
            if self.ready:
                self.apply(t, self.previous, changes, buffered=True)
        except Exception:
            self.last = None
            raise

    def accept(self, msg):
        first, end, prev = msg["U"], msg["u"], msg["pu"]
        if any(type(n) is not int for n in (first,end,prev)) or not 0 <= prev < first <= end:
            raise ValueError("IDs de profundidad inválidos")
        if not self.ready:
            if end < self.anchor:
                return False
            if first > self.anchor:
                raise ValueError("Snapshot sin solapamiento")
        elif msg == self.previous:
            self.duplicates += 1
            return False
        elif prev != self.last or end <= self.last:
            raise ValueError("Discontinuidad pu/u")
        self.last, self.previous = end, msg
        return True

    def update(self, t, msg):
        if self.anchor is None:
            if len(self.pending) >= 500:
                raise ValueError("Búfer agotado")
            self.pending.append(msg)
            return
        try:
            if self.accept(msg):
                self.apply(t, msg, list(levels(msg)))
        except Exception:
            self.last = None
            raise

    def apply(self, t, msg, changes, buffered=False):
        self.book.apply(t, msg["E"]*1000, False, changes, buffered=buffered, sequenced=not buffered)
        if not self.book.top():
            self.last = None
            raise ValueError("Libro inválido o pausa >2 s")

    def sample(self, cut, width):
        if self.ready:
            return self.book.sample(cut, width)


class Asset:
    def __init__(self, symbol):
        self.symbol = symbol
        self.sync = Sync()
        self.stats = Counter()
        self.online = set()
        self.latest = {}
        self.oi = None
        self.row = None
        self.uncovered = 0
        self.latency_sum = 0
        self.latency_max = None
        self.reset_flow()

    def reset_flow(self):
        self.cvd = D(0)
        self.trade_id = None
        self.prints = defaultdict(lambda: [D(0), D(0)])
        self.flow_gap = True

    def trade(self, msg):
        n = msg["a"]
        if self.trade_id is not None:
            if n == self.trade_id:
                self.stats["duplicate_trades"] += 1
                return
            if n < self.trade_id:
                raise ValueError("aggTrade fuera de orden")
            if n > self.trade_id+1:
                self.stats["missing_trades"] += n-self.trade_id-1
                self.reset_flow()
        p, q = D(msg["p"]), D(msg["q"])
        if not (p.is_finite() and q.is_finite() and p > 0 and q > 0 and type(msg["m"]) is bool):
            raise ValueError("aggTrade inválido")
        self.trade_id = n
        self.cvd += -q if msg["m"] else q
        self.prints[p][int(msg["m"])] += q

    def sample(self, cut):
        book = self.sync.sample(cut, WIDTHS[self.symbol])
        self.uncovered = self.uncovered+1 if book and None in book["depth"][1] else 0
        self.stats["seconds"] += 1
        if book:
            self.stats["book"] += 1
            for bp, pair in zip((5,10,25), book["depth"]):
                if None not in pair:
                    self.stats[f"both_{bp}"] += 1
            if book["signal"] is not None:
                self.stats["signal"] += 1
        flow = "market" in self.online and not self.flow_gap
        buy, sell = (sum((q[i] for q in self.prints.values()), D(0)) for i in (0,1))
        self.row = dict(cut=cut, book=book, oi=self.oi if cut-self.latest.get("openInterest",0) <= 90*SECOND else None,
                        buy=float(buy) if flow else None, sell=float(sell) if flow else None,
                        cvd=float(self.cvd) if flow else None,
                        prints=[[float(p),float(b),float(a)] for p,(b,a) in
                                sorted(self.prints.items(), reverse=True)] if flow else [])
        self.prints.clear()
        self.flow_gap = False
