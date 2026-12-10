"""Size-tiered, case-aware hazard classification.

Instead of one rigid safety margin, every hazard region gets its own
clearance budget:  footprint + tier margin + shadow-blindness margin + latency drift.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from ..config import LatencyConfig, PlannerConfig, RoverConfig
from ..perception.negative_obstacle import shadow_relief_lower_bound
from ..types import ClearanceBudget, HazardMap, HazardRegion, SizeTier, Sun


def classify(depth_m: float, extent_m: float, ambiguity: float, rover: RoverConfig, pc: PlannerConfig) -> SizeTier:
    if depth_m >= pc.no_go_depth_m or (ambiguity >= pc.detour_ambiguity and extent_m >= pc.no_go_blind_extent_m):
        return SizeTier.NO_GO
    small = extent_m < 2 * rover.footprint_radius_m
    if depth_m >= rover.max_step_m * 2 or (ambiguity >= pc.detour_ambiguity and not small):
        return SizeTier.DETOUR
    if ambiguity >= pc.detour_ambiguity:  # small blind pit: avoid it, shadow margin covers the unknown
        return SizeTier.CAUTION
    if depth_m >= rover.max_step_m * 0.5:
        return SizeTier.CAUTION
    return SizeTier.NEGLIGIBLE


def build_regions(hm: HazardMap, sun: Sun, rover: RoverConfig, pc: PlannerConfig, lat: LatencyConfig) -> HazardMap:
    g = hm.grid
    res = g.resolution_m
    candidate = hm.geom_hazard | hm.shadow_blind
    # merge pieces of one feature split by a thin gap (lit wall / dark wall / occluded strip)
    bridge = candidate | (hm.occluded & ndimage.binary_dilation(candidate, iterations=2))
    labels, n = ndimage.label(ndimage.binary_dilation(bridge, iterations=2))
    xs, ys = g.xy_mesh()
    regions: list[HazardRegion] = []
    for i in range(1, n + 1):
        # unknown ground right behind a known drop's rim is treated as part of that drop
        mask = ndimage.binary_fill_holes((labels == i) & bridge)  # unseen middle of a hole is still the hole
        if mask.sum() < 3:
            continue
        rr, cc = np.nonzero(mask)
        extent = float(max(np.ptp(rr), np.ptp(cc)) + 1) * res
        if not (mask & candidate).any():
            continue
        ambiguity = float((mask & (hm.shadow_blind | hm.occluded)).sum() / mask.sum())
        ring = ndimage.binary_dilation(mask, iterations=3) & hm.known
        z = hm.elevation_m[ring | (mask & hm.known)]
        z = z[np.isfinite(z)]
        # robust relief: 2nd-98th percentile, so a few bad stereo matches can't fake a cliff
        stereo_relief = float(np.percentile(z, 98) - np.percentile(z, 2)) if z.size else 0.0
        shadow_lb = shadow_relief_lower_bound(mask & hm.shadow_blind, g, sun)
        depth, basis = (shadow_lb, "shadow-length lower bound") if shadow_lb > stereo_relief else (stereo_relief, "measured relief")
        tier = classify(depth, extent, ambiguity, rover, pc)
        budget = ClearanceBudget(
            footprint_m=rover.footprint_radius_m,
            tier_m=pc.tier_margin_m[tier],
            shadow_m=round(pc.shadow_margin_m * ambiguity, 2) if tier > SizeTier.NEGLIGIBLE else 0.0,
            latency_m=rover.speed_mps * lat.expected_p95_s,
        )
        regions.append(HazardRegion(i, tier, mask, (float(xs[mask].mean()), float(ys[mask].mean())),
                                    extent, depth, basis, ambiguity, budget))
    hm.regions = regions
    return hm
