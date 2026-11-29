"""Causal path forecasts and grouped population-level energy models."""

from __future__ import annotations

import math
from bisect import bisect_left
from collections import defaultdict

import numpy as np
from scipy.optimize import nnls

from dart_ev.stage7.common import require

TIME_METHODS = ("F0", "HA", "CA", "HT", "CT", "H-TD", "H+C-fixed", "H+C-entry")
ENTRY_GRID = ((0., 180.), (5., 240.), (10., 480.), (25., 900.))
FIXED_GRID = (0., .25, .5, .75, 1.)


def causal_view(value, cutoff, edge_ids):
    require(set(value) == {"horizon_s", "cutoff_s", "current"}, "future or label columns supplied to forecast")
    require(value["horizon_s"] == value["cutoff_s"] == cutoff, "forecast requires an exactly stopped control")
    require(value["current"].keys() == edge_ids, "causal edge membership differs")
    for series in value["current"].values():
        require(len(series) == 4 and all(math.isfinite(n) and n >= 0 for n in series), "invalid causal observation")
    return value["current"]


def combine(history, geometry, cutoff):
    """Pool like primitives only over individually supported draw-link windows."""
    totals = defaultdict(lambda: [0., 0., 0., 0.])
    profile = defaultdict(lambda: defaultdict(lambda: [0., 0.]))
    require(history and len({record["draw"] for record in history}) == len(history),
            "historical records lack independent draw identities")
    for record in history:
        data = record["observations"]
        require(data["cutoff_s"] == cutoff, "historical cutoff mismatch")
        for edge, (weight, weighted, count, duration) in data["current"].items():
            if weight >= 30:
                totals[edge][0] += weight
                totals[edge][1] += weighted
            if count >= 3:
                totals[edge][2] += count
                totals[edge][3] += duration
        for edge, points in data["entry_profiles"].items():
            for clock, (count, duration) in points.items():
                if count >= 3:
                    profile[edge][int(clock)][0] += count
                    profile[edge][int(clock)][1] += duration
    return {edge: {"snap": totals[edge], "time": [[clock, t[1]/t[0]] for clock,t in sorted(profile[edge].items())]}
            for edge in geometry}


def snapshot(series, quantity, length, free):
    weight, weighted, count, duration = series
    if quantity == "A":
        return (length / max(.5, weighted/weight), weight) if weight >= 30 else (free, 0.)
    return (duration/count, count) if count >= 3 else (free, 0.)


def profile_cost(points, clock, fallback):
    if not points:
        return fallback, False
    pos = bisect_left(points, [clock])
    if pos == 0:
        value = points[0][1]
        distance = points[0][0] - clock
    elif pos == len(points):
        value = points[-1][1]
        distance = clock - points[-1][0]
    else:
        a, b = points[pos-1], points[pos]
        distance = min(clock-a[0], b[0]-clock)
        if b[0] - a[0] > 600:
            value = (a if clock-a[0] < b[0]-clock else b)[1]
        else:
            value = a[1] + (b[1]-a[1]) * (clock-a[0])/(b[0]-a[0])
    return (value, True) if distance <= 450 else (fallback, False)


def route_times(routes, geometry, observed, profile, request, cutoff, *, fixed, entry):
    rows = {}
    for route in routes:
        totals = {key: 0. for key in TIME_METHODS}
        supported = dict(totals)
        horizon_total = lane_total = 0.
        for index, edge in enumerate(route["edges"]):
            meta = geometry[edge]
            length = meta["length_m"]
            free = length/meta["speed_mps"]
            history = profile[edge]
            detail = observed[edge]
            ha, wa = snapshot(history["snap"], "A", length, free)
            ht, wt = snapshot(history["snap"], "T", length, free)
            ca, wc = snapshot(detail, "A", length, free)
            ct, nt = snapshot(detail, "T", length, free)
            connector = route["connector_s"][index] if index < len(route["connector_s"]) else 0.
            terms = {"F0": (free, False), "HA": (ha, bool(wa)), "HT": (ht, bool(wt)),
                     "CA": (ca, bool(wc)), "CT": (ct, bool(nt))}
            for key in TIME_METHODS[5:]:
                clock = request + totals[key]
                trend, profile_support = profile_cost(history["time"], clock, ht)
                anomaly = ct-ht if nt and wt else 0.
                if key == "H-TD":
                    correction = 0.
                elif key == "H+C-fixed":
                    correction = fixed*anomaly
                else:
                    kappa, decay = entry
                    scale = nt/(nt+kappa) if nt else 0.
                    correction = anomaly*scale*math.exp(-(clock-cutoff)/decay)
                    horizon_total += length*(clock-cutoff)
                    if nt and wt:
                        lane_total += length
                capped = max(length/45., min(4.*max(trend, free), trend+correction))
                terms[key] = (capped, profile_support or bool(wt))
            for method, (increment, has_support) in terms.items():
                totals[method] += increment + connector
                supported[method] += length*has_support
        route_length = route["external_m"]
        rows[route["route"]] = {"times": totals, "coverage": {k:v/route_length for k,v in supported.items()},
                                 "entry_age_s": horizon_total/route_length,
                                 "anomaly_share": lane_total/route_length}
    return rows


def energy_features(route, predicted_s, *, feature_level):
    km = (route["external_m"]+route["internal_m"])/1000
    hours = predicted_s/3600
    features = [1., km, hours]
    if feature_level in ("historical", "full"):
        features.append(route["junctions"]/100)
    if feature_level == "full":
        features.append(km*(km/max(hours, 0.0005)/50)**2)
    return features


def energy_fit(rows, *, method, feature_level):
    """Nonnegative ridge with a scale for a small number of interpretable features."""
    require(len({row["draw"] for row in rows}) >= 3, "energy fitting needs at least three independent draws")
    x = np.array([energy_features(r["route"], r["prediction"]["times"][method], feature_level=feature_level) for r in rows])
    y = np.array([r["peak_wh"] / 1000 for r in rows])
    scaling = np.maximum(x.std(axis=0), .1)
    penalty = .1*np.eye(x.shape[1])
    penalty[0, 0] = 0
    coefficients, _ = nnls(np.vstack((x/scaling, penalty)), np.r_[y, np.zeros(x.shape[1])])
    return (coefficients/scaling).tolist()


def peak_forecast(method, route, times, coefficients, ev):
    if method == "E-D":
        return (route["external_m"] + route["internal_m"]) * ev["comparison_kwh_per_km"]
    hints = energy_features(route, times, feature_level=method)
    return max(0., 1000.*sum(a*b for a,b in zip(coefficients, hints, strict=True)))
