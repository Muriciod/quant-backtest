"""Libro agregado por precio. Relojes UTC en µs, precios y tamaños Decimal."""
from collections import Counter, defaultdict, deque
from decimal import Decimal

SECOND = 1_000_000
BANDS = (5, 10, 25)
SIDES = ("bid", "ask")


class Book:
    def __init__(self, snapshot_limit=None):
        self.snapshot_limit = snapshot_limit
        self.stats = Counter()
        self.local = self.exchange = self.cut = -1
        self._just_snapshot = False
        self._reset()

    def _reset(self):
        self.levels = {s: {} for s in SIDES}
        self.bbo = None
        self.history = deque(maxlen=5)
        self.previous = None

    def top(self):
        return self.bbo

    def apply(self, local: int, exchange: int, snapshot: bool, changes, *, buffered=False, sequenced=False):
        """Lote completo en orden de recepción. Nunca exponer estados intermedios."""
        # Un solo lote retenido puede acompañar al snapshot antes del primer corte.
        attached = buffered and self._just_snapshot and not snapshot and local == self.local
        # Dos mensajes nativos pueden compartir µs. El adaptador ya comprobó pu/u.
        tied = local == self.local and (attached or (sequenced and not snapshot))
        if local <= self.cut or (local <= self.local and not tied) or exchange < 0 or not changes:
            raise ValueError("Lote vacío o fuera de orden")
        for side, price, size in changes:
            if (side not in SIDES or not price.is_finite() or price <= 0
                    or not size.is_finite() or size < 0):
                raise ValueError("Nivel L2 inválido")
        if self.local >= 0 and local - self.local > 2 * SECOND:
            self.stats["gaps"] += 1
            self._reset()
        self.local, self.exchange = local, exchange
        self._just_snapshot = snapshot
        self.stats["batches"] += 1
        self.stats["rows"] += len(changes)
        if snapshot:
            self.stats["snapshots"] += 1
            self._reset()
        elif self.bbo is None:
            self.stats["skipped"] += len(changes)
            return
        for side, price, size in changes:
            if size:
                self.levels[side][price] = size
            else:
                self.levels[side].pop(price, None)
        bids, asks = self.levels["bid"], self.levels["ask"]
        if not bids or not asks:
            self.stats["empty"] += 1
            self._reset()
            return
        bid, ask = max(bids), min(asks)
        if bid >= ask:
            self.stats["crossed"] += 1
            self._reset()
            return
        self.bbo = bid, bids[bid], ask, asks[ask]
        if snapshot:
            # No extender la cobertura con actualizaciones aisladas lejanas.
            self.edges = [sorted({p for s,p,_ in changes if s == side},
                                 reverse=side == "bid")[:self.snapshot_limit][-1]
                          for side in SIDES]

    def sample(self, cut: int, width: Decimal):
        """Una observación por corte creciente. Las bandas son inclusivas."""
        if cut < self.local or cut <= self.cut or width <= 0:
            raise ValueError("Corte o ancho inválido")
        if cut - self.cut != SECOND:
            self.previous = None
            self.history.clear()
        self.cut = cut
        if not self.bbo or cut - self.local > 2 * SECOND:
            return None
        bid, _, ask, _ = self.bbo
        mid = (bid + ask) / 2
        bp = mid / 10000
        heat = defaultdict(lambda: [0, 0])
        depth = [[None, None] for _ in BANDS]
        peaks = [None, None]
        inside = self.edges[0] <= bid and ask <= self.edges[1]
        for i, side in enumerate(SIDES if inside else ()):
            direction = 1 if i else -1
            reach = (self.edges[i] - mid) * direction
            near = [(p, q, abs(p-mid)) for p, q in self.levels[side].items()
                    if abs(p-mid) <= 25*bp and abs(p-mid) <= reach]
            for p, q, _ in near:
                heat[p // width * width][i] += q
            for j, band in enumerate(BANDS):
                if reach >= band * bp:
                    depth[j][i] = sum(q for _,q,d in near if d <= band * bp)
            candidates = [(q, -d, p) for p,q,d in near if d <= 10 * bp]
            if depth[1][i] is not None and candidates:
                q, neg_dist, p = max(candidates)
                old = self.previous and self.previous[1][i]
                streak = old[3]+1 if old and p == old[0] else 1
                peaks[i] = [p, q, -neg_dist / bp, streak]

        b, a = depth[1]
        obi = ratio = change = None
        if None not in (b, a):
            if b+a:
                obi = (b-a)/(b+a)
            if a:
                ratio = b/a
            if self.previous and None not in self.previous[0]:
                change = [float(x-y) for x,y in zip(depth[1], self.previous[0])]
        restart = self.previous is None
        self.previous = depth[1], peaks
        if obi is None:
            self.history.clear()
        else:
            self.history.append(obi)
        signal = float(sum(self.history)/5) if len(self.history) == 5 else None

        def numbers(values):
            return [float(v) if v is not None else None for v in values]

        return dict(local=self.local, exchange=self.exchange, restart=restart,
                    bid=float(bid), ask=float(ask),
                    mid=float(mid), spread=float((ask-bid)/bp),
                    depth=[numbers(pair) for pair in depth], change=change,
                    obi=float(obi) if obi is not None else None,
                    ratio=float(ratio) if ratio is not None else None, signal=signal,
                    peaks=[numbers(p) if p else None for p in peaks],
                    edges=numbers(self.edges) if inside else None,
                    heat=[numbers([p, *pair]) for p,pair in sorted(heat.items())])
