"""Spatial sharding of actors over n worker processes (pure numpy, no game imports).

The map is cut into n vertical strips (the city is 11 km east-west, 7 km north-south) whose borders sit at quantiles of
the actor x positions, so every worker owns about N/n actors.  Borders move slowly (EMA) and an actor only changes owner
once it is HYST metres past the border, so nobody ping-pongs between two workers.  An actor within MARGIN metres of a border
is also needed by the neighbour as a read-only "ghost" (cars brake behind a car in the next shard).

  sh = Shards(n)
  sh.rebalance(xs)                  # every second or so: new borders from all actor x positions
  owner = sh.assign(xs, owner)      # -> owner index per actor (keeps the old one inside the hysteresis band)
  ghosts = sh.ghost_for(xs, owner)  # -> list per shard of actor indices it must also see
"""
import numpy as np

MARGIN = 40.0
HYST = 8.0
EMA = 0.8                       # share of the way to the new quantiles taken at each rebalance ...
MAX_STEP = 180.0                # ... allows borders to track fast boulevard driving without collapsing a shard


class Shards:
    def __init__(self, n, lo=-6000.0, hi=6000.0):
        self.n = max(1, int(n))
        self.edges = np.linspace(lo, hi, self.n + 1)[1:-1]          # n - 1 inner borders

    def rebalance(self, xs, weights=None):
        if self.n == 1 or len(xs) < 4 * self.n:
            return self.edges
        arr = np.asarray(xs, float)
        if weights is not None and len(weights) == self.n:
            cum = np.cumsum(weights)[:-1] / float(sum(weights))
        else:
            cum = np.arange(1, self.n) / self.n
        q = np.quantile(arr, cum)
        # If any shard has collapsed (<15% of its target share) or border lagged >160 m behind, snap directly.
        counts = np.bincount(np.searchsorted(self.edges, arr), minlength=self.n)
        collapsed = any(c < 0.15 * len(arr) / self.n for c in counts)
        if collapsed or float(np.max(np.abs(q - self.edges))) > 160.0:
            self.edges = q
        else:
            self.edges = self.edges + np.clip((q - self.edges) * EMA, -MAX_STEP, MAX_STEP)
        return self.edges

    def assign(self, xs, owner=None):
        xs = np.asarray(xs, float)
        new = np.searchsorted(self.edges, xs).astype(np.int32)
        if owner is None:
            return new
        owner = np.asarray(owner, np.int32)
        lo = np.concatenate(([-np.inf], self.edges))[owner]          # owner's own strip, widened by HYST
        hi = np.concatenate((self.edges, [np.inf]))[owner]
        stay = (xs >= lo - HYST) & (xs < hi + HYST)
        return np.where(stay, owner, new).astype(np.int32)

    def ghost_for(self, xs, owner, extra=0.0):
        xs = np.asarray(xs, float)
        owner = np.asarray(owner, np.int32)
        out = [[] for _ in range(self.n)]
        if self.n == 1:
            return out
        # Narrow strips can have more than one neighbour inside the horizon.
        margin = MARGIN + extra
        for i in range(self.n):
            lo = self.edges[i-1] if i else -np.inf
            hi = self.edges[i] if i < self.n-1 else np.inf
            out[i] = np.flatnonzero((owner != i) & (xs >= lo - margin) & (xs <= hi + margin)).tolist()
        return out
