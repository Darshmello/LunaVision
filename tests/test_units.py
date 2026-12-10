"""Small unit tests for the pieces with crisp, hand-checkable behaviour."""
import numpy as np

from lunavision.config import LatencyConfig, PlannerConfig, RoverConfig
from lunavision.perception.latency import SimulatedLatency
from lunavision.perception.negative_obstacle import shadow_relief_lower_bound
from lunavision.planning.planner import astar
from lunavision.planning.tiers import classify
from lunavision.sim.terrain import cast_shadows
from lunavision.types import GridSpec, SizeTier, Sun


def test_tiers_are_proportional():
    rv, pc = RoverConfig(), PlannerConfig()
    assert classify(0.05, 1.0, 0.0, rv, pc) == SizeTier.NEGLIGIBLE
    assert classify(0.2, 1.0, 0.0, rv, pc) == SizeTier.CAUTION
    assert classify(0.8, 4.0, 0.0, rv, pc) == SizeTier.DETOUR
    assert classify(2.0, 10.0, 0.0, rv, pc) == SizeTier.NO_GO
    assert classify(0.1, 12.0, 0.9, rv, pc) == SizeTier.NO_GO  # big + blind: assume the worst


def test_wall_casts_expected_shadow():
    h = np.zeros((5, 40)); h[:, 5] = 1.0  # 1 m wall, sun low in the west (behind it)
    sh = cast_shadows(h, 0.5, Sun(elevation_deg=10.0, azimuth_deg=180.0))
    length_m = sh[2].sum() * 0.5
    assert abs(length_m - 1.0 / np.tan(np.deg2rad(10))) < 1.0  # ~5.7 m


def test_shadow_length_gives_relief_bound():
    g = GridSpec(5, 40, 0.5)
    m = np.zeros(g.shape, bool); m[2, 6:18] = True  # 6 m shadow
    lb = shadow_relief_lower_bound(m, g, Sun(10.0, 180.0))
    assert abs(lb - 6.0 * np.tan(np.deg2rad(10))) < 0.01


def test_latency_is_seeded_and_spikes():
    a = SimulatedLatency(LatencyConfig(spike_prob=0.5), seed=1)
    b = SimulatedLatency(LatencyConfig(spike_prob=0.5), seed=1)
    sa, sb = [a.sample() for _ in range(50)], [b.sample() for _ in range(50)]
    assert sa == sb and max(sa) > 3.0


def test_latency_worker_drops_stale_frames():
    from lunavision.types import DepthSource, SensorFrame
    q = SimulatedLatency(LatencyConfig(base_s=1.2, jitter_s=0.0), seed=0)
    z = np.zeros((2, 2))
    for k in range(4):  # frames every 0.5 s, each takes 1.2 s
        q.submit(SensorFrame(k * 0.5, (0, 0), DepthSource.STEREO, z, z, z > 0, z > 0))
    done = q.pop_ready(10.0)
    assert [f.t_capture_s for f, _ in done] == [0.0, 1.5] and q.dropped == 2


def test_astar_goes_around_wall():
    cost = np.ones((10, 10)); lethal = np.zeros((10, 10), bool); lethal[1:10, 5] = True
    path = astar(cost, lethal, (9, 0), (9, 9))
    assert path is not None and all(not lethal[c] for c in path) and min(r for r, _ in path) == 0
