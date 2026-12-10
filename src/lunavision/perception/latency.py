"""[SIMULATED] Inference latency layer.

Nothing actually sleeps. Each frame is stamped with a sampled processing delay
and only becomes usable once the simulated clock passes its finish time.
Seeded, so latency spikes replay identically.

[SIMPLIFICATION] One inference worker (like one GPU running the depth model)
with a one-slot "latest frame" buffer: while the worker is busy, a newer frame
replaces the waiting one and the older waiting frame is dropped. That is what
makes a spike dangerous: the map stops updating while the rover keeps moving.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..config import LatencyConfig
from ..types import SensorFrame


@dataclass
class _Job:
    ready_at_s: float
    frame: SensorFrame


class SimulatedLatency:
    def __init__(self, cfg: LatencyConfig, seed: int):
        self.cfg = cfg
        self.rng = np.random.default_rng(seed + 99)
        self._running: _Job | None = None
        self._waiting: SensorFrame | None = None
        self.dropped = 0

    def sample(self) -> float:
        lat = self.cfg.base_s + abs(self.rng.normal(0.0, self.cfg.jitter_s))
        if self.rng.random() < self.cfg.spike_prob:
            lat += self.cfg.spike_s
        return float(lat)

    def _start(self, frame: SensorFrame, at_s: float) -> None:
        self._running = _Job(max(at_s, frame.t_capture_s) + self.sample(), frame)

    def submit(self, frame: SensorFrame) -> None:
        if self._running is None:
            self._start(frame, frame.t_capture_s)
        else:
            if self._waiting is not None:
                self.dropped += 1
            self._waiting = frame

    def pop_ready(self, now_s: float) -> list[tuple[SensorFrame, float]]:
        """Frames finished by `now_s`, oldest first, as (frame, end-to-end latency)."""
        out = []
        while self._running is not None and self._running.ready_at_s <= now_s:
            job = self._running
            out.append((job.frame, job.ready_at_s - job.frame.t_capture_s))
            self._running = None
            if self._waiting is not None:
                self._start(self._waiting, job.ready_at_s)
                self._waiting = None
        return out
