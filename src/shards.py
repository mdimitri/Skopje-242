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
MAX_STEP = 60.0                 # ... but never more than this many metres (a border sweeping through a crowd hands a lot of cars on)


class Shards:
    def __init__(self, n, lo=-6000.0, hi=6000.0):
        self.n = max(1, int(n))
        self.edges = np.linspace(lo, hi, self.n + 1)[1:-1]          # n - 1 inner borders

    def rebalance(self, xs):
        if self.n == 1 or len(xs) < 4 * self.n:
            return self.edges
        q = np.quantile(np.asarray(xs, float), np.arange(1, self.n) / self.n)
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

    def ghost_for(self, xs, owner):
        xs = np.asarray(xs, float)
        owner = np.asarray(owner, np.int32)
        out = [[] for _ in range(self.n)]
        if self.n == 1:
            return out
        lo = np.concatenate(([-np.inf], self.edges))[owner]
        hi = np.concatenate((self.edges, [np.inf]))[owner]
        left = np.nonzero((xs - lo < MARGIN) & (owner > 0))[0]       # near the border with the shard to the west
        right = np.nonzero((hi - xs < MARGIN) & (owner < self.n - 1))[0]
        for i in left:
            out[owner[i] - 1].append(int(i))
        for i in right:
            out[owner[i] + 1].append(int(i))
        return out
