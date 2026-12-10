"""Cost map + A* + human-readable detour rationale."""
from __future__ import annotations

import heapq
import math

import numpy as np
from scipy import ndimage

from ..config import PlannerConfig, RoverConfig
from ..types import Cell, DetourReason, HazardMap, HazardRegion, SizeTier, XY


def hard_floor_m(reg: HazardRegion) -> float:
    """Closest the rover centre may EVER get. NO_GO keeps its whole tier margin as hard."""
    b = reg.clearance
    return b.footprint_m + b.latency_m + (b.tier_m if reg.tier == SizeTier.NO_GO else 0.0)


def build_costmap(hm: HazardMap, pc: PlannerConfig, rover: RoverConfig, fixed_margin_only: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Returns (cost per cell, lethal mask).

    Hard rule: rover centre may not come within footprint (+ latency drift) of a hazard.
    Soft rule: between that and the region's required clearance, cost rises toward
    the edge. So the planner keeps the full margin when it is cheap and only
    squeezes when there is no other way (tight clearance is case-dependent, not banned).
    """
    res = hm.grid.resolution_m
    cost = np.ones(hm.grid.shape)
    lethal = np.zeros(hm.grid.shape, bool)
    if fixed_margin_only:  # baseline: every slope hazard, one fixed margin
        if hm.geom_hazard.any():
            d = ndimage.distance_transform_edt(~hm.geom_hazard) * res
            lethal |= d < rover.footprint_radius_m
        return cost, lethal
    cost += pc.shadow_cell_cost * hm.shadow_blind + pc.occluded_cell_cost * hm.occluded
    for reg in hm.regions:
        if reg.tier == SizeTier.NEGLIGIBLE:
            cost += 0.5 * reg.mask
            continue
        d = ndimage.distance_transform_edt(~reg.mask) * res
        hard = hard_floor_m(reg)
        lethal |= d < hard
        band = (d >= hard) & (d < reg.clearance.required_m)
        frac = (reg.clearance.required_m - d) / max(reg.clearance.required_m - hard, 1e-6)
        cost += np.where(band, pc.soft_cost[reg.tier] * frac, 0.0)
    return cost, lethal


_NBRS = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
         (-1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (1, 1, math.sqrt(2))]


def astar(cost: np.ndarray, lethal: np.ndarray, start: Cell, goal: Cell) -> list[Cell] | None:
    rows, cols = cost.shape
    g = {start: 0.0}
    parent: dict[Cell, Cell] = {}
    h = lambda c: math.hypot(c[0] - goal[0], c[1] - goal[1])  # admissible: min cell cost is 1
    open_ = [(h(start), 0.0, start)]
    closed: set[Cell] = set()
    while open_:
        _, gc, cur = heapq.heappop(open_)
        if cur == goal:
            path = [cur]
            while cur in parent:
                cur = parent[cur]
                path.append(cur)
            return path[::-1]
        if cur in closed:
            continue
        closed.add(cur)
        for dr, dc, step in _NBRS:
            nr, nc = cur[0] + dr, cur[1] + dc
            if not (0 <= nr < rows and 0 <= nc < cols) or lethal[nr, nc]:
                continue
            ng = gc + step * 0.5 * (cost[cur] + cost[nr, nc])
            if ng < g.get((nr, nc), math.inf):
                g[(nr, nc)] = ng
                parent[(nr, nc)] = cur
                heapq.heappush(open_, (ng + h((nr, nc)), ng, (nr, nc)))
    return None


def plan(hm: HazardMap, pose: XY, goal: XY, pc: PlannerConfig, rover: RoverConfig, baseline: bool = False) -> list[XY] | None:
    cost, lethal = build_costmap(hm, pc, rover, fixed_margin_only=baseline)
    s, gcell = hm.grid.to_cell(pose), hm.grid.to_cell(goal)
    if lethal[s]:  # new info put us inside a margin: allow a costly local escape
        rr, cc = np.ogrid[: lethal.shape[0], : lethal.shape[1]]
        near = (rr - s[0]) ** 2 + (cc - s[1]) ** 2 <= 9
        lethal = lethal & ~near
        cost = cost + 50.0 * near
    cells = astar(cost, lethal, s, gcell)
    return None if cells is None else [hm.grid.to_xy(c) for c in cells]


def explain(hm: HazardMap, path: list[XY], start: XY, goal: XY, first_seen: dict[int, tuple[XY, float]]) -> list[DetourReason]:
    """For each hazard: how close did we pass, what was required, and why that much."""
    if not path:
        return []
    g = hm.grid
    p = np.asarray(path)
    line = np.linspace(start, goal, 200)
    xs, ys = g.xy_mesh()
    out: list[DetourReason] = []
    for reg in hm.regions:
        if reg.tier == SizeTier.NEGLIGIBLE:
            continue
        hx, hy = xs[reg.mask], ys[reg.mask]
        dmin = lambda pts: float(np.min(np.hypot(hx[None, :] - pts[:, :1], hy[None, :] - pts[:, 1:2])))
        clear, straight = dmin(p), dmin(line)
        b = reg.clearance
        action = "detoured (it blocked the straight line)" if straight < b.required_m else "skirted"
        bound = ">=" if reg.depth_basis.startswith("shadow") else "~"
        blind = f" · {reg.ambiguity_frac:.0%} blind (shadow/occluded)" if reg.ambiguity_frac > 0.05 else ""
        fs = first_seen.get(reg.id)
        seen = f" · spotted {dmin(np.asarray([fs[0]])):.0f} m away at t={fs[1]:.0f}s" if fs else ""
        floor = hard_floor_m(reg)
        verdict = "" if clear >= b.required_m else (f" · TIGHT, hard floor {floor:.1f} m held" if clear >= floor
                                                    else f" · VIOLATED hard floor {floor:.1f} m")
        text = (f"{reg.tier.name} · {action}{blind} · depth {bound}{reg.est_depth_m:.1f} m ({reg.depth_basis}){seen}\n"
                f"clearance kept {clear:.1f} m / wanted {b.required_m:.1f} m = {b.footprint_m:.1f} body + "
                f"{b.tier_m:.1f} tier + {b.shadow_m:.1f} blind + {b.latency_m:.2f} lag{verdict}")
        out.append(DetourReason(reg.id, reg.tier, text, clear, b.required_m,
                                fs[0] if fs else None, fs[1] if fs else None))
    out.sort(key=lambda r: (-int(r.tier), r.clearance_m))
    return out
