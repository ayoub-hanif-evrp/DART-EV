"""Independent release checks for conditional denominators, loss and the verdict."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import fsum, isclose, sqrt

import numpy as np
from scipy.stats import t

from dart_ev.stage7.common import read, require, save
from dart_ev.stage8.inputs import OUT
from dart_ev.stage8.seal import require_lock


def near(value, expected, message):
    require(isclose(value, expected, rel_tol=1e-12, abs_tol=1e-8), message)


def check_panel(panel, records, hold):
    fit = hold["settings"]
    band = fit["soc_band"]
    rows = [r for r in records if r["soc"] in band]
    collections = defaultdict(list)
    for row in rows:
        collections[row["arm"], row["policy"]].append(row)
    for result in panel["rates"]:
        menu = collections[result["arm"], result["method"]]
        count = len(menu)
        chosen = [r for r in menu if r["route"] is not None]
        unsafe = sum(r["reserve_violation"] is True for r in chosen)
        unknown = sum(r["reserve_violation"] is None for r in chosen)
        known = len(chosen) - unknown
        require(
            (known, unknown, unsafe)
            == (
                result["chosen_known"],
                result["reserve_unknown"],
                result["violations"],
            ),
            "numbers of known and unknown choices differ",
        )
        near(
            result["V_hi"],
            100 * (unsafe + unknown) / count,
            "all-request upper breach differs",
        )
        if chosen:
            near(
                result["V_chosen_lo"],
                100 * unsafe / len(chosen),
                "conditional lower breach differs",
            )
            near(
                result["V_chosen_hi"],
                100 * (unsafe + unknown) / len(chosen),
                "conditional upper breach differs",
            )
        if known:
            near(
                result["V_chosen_known"],
                100 * unsafe / known,
                "conditional known breach differs",
            )
        for i, tag in enumerate(("lo", "hi")):
            near(
                result[f"loss_{tag}_s"],
                fsum(r["bounds"][i] for r in menu) / count,
                "mean loss bound differs",
            )
    ncomparisons = 0
    for comparator, result in panel["comparisons"].items():
        chosen = result["candidate"]
        candidates = collections["U2", chosen]
        base = {
            (r["draw"], r["origin"], r["soc"]): r for r in collections["U2", comparator]
        }
        block = defaultdict(list)
        for new in candidates:
            d, o, s = (new[k] for k in ("draw", "origin", "soc"))
            block[d].append((base[d, o, s], new))
        values = []
        unsafe = []
        for _, pairs in sorted(block.items()):
            guard = [[], []]
            counter = [[0, 0, 0], [0, 0, 0]]
            for a, b in pairs:
                for j, p in enumerate((a, b)):
                    if p["route"] is not None:
                        counter[j][0] += p["reserve_violation"] is True
                        counter[j][1] += p["reserve_violation"] is None
                        counter[j][2] += 1
                for j in (0, 1):
                    val = (
                        a["bounds"][j] - b["bounds"][1 - j]
                        if a["route"] != b["route"]
                        else 0.0
                    )
                    guard[j].append(val)
            values.append([fsum(x) / len(x) for x in guard])
            unsafe.append(counter)
        n = len(values)
        assignment = np.random.default_rng(fit["bootstrap_seed"]).integers(
            n, size=(fit["bootstrap_repetitions"], n)
        )
        for j, tag in enumerate(("lo", "hi")):
            observed = np.array(values)[:, j]
            center = fsum(observed) / n
            width = t.isf(0.025, n - 1) * sqrt(
                fsum((x - center) ** 2 for x in observed) / (n * (n - 1))
            )
            summary = result[f"dLoss_{tag}"]
            near(center, summary["mean"], "mean paired loss differs")
            near(center - width, summary["lo"], "paired loss lower CI differs")
            near(center + width, summary["hi"], "paired loss upper CI differs")
            for value, expected in zip(
                np.quantile(observed[assignment].mean(axis=1), [0.025, 0.975]),
                summary["bootstrap"],
                strict=True,
            ):
                near(value, expected, "paired loss bootstrap differs")
        collected = np.array(unsafe)[assignment].sum(axis=1)
        valid = (collected[:, :, 2] > 0).all(axis=1)
        eligible = collected[valid]
        baseline, test = eligible[:, 0, :].T, eligible[:, 1, :].T
        lo = 100 * (baseline[0] / baseline[2] - (test[0] + test[1]) / test[2])
        hi = 100 * ((baseline[0] + baseline[1]) / baseline[2] - test[0] / test[2])
        require(
            int(valid.sum()) == result["chosen_breach_defined_replicates"],
            "bootstrap denominator differs",
        )
        if len(lo):
            for point, expected in zip(
                (np.quantile(lo, 0.025), np.quantile(hi, 0.975)),
                result["chosen_breach_bootstrap_bounds"],
                strict=True,
            ):
                near(point, expected, "conditional breach bootstrap differs")
        ncomparisons += 1
    return ncomparisons


def main():
    hold = require_lock()
    data = read(OUT / "analysis.json")
    results = {
        "retrospective_comparisons": check_panel(
            data["retro"], read(OUT / "retro_decisions.json"), hold
        )
    }
    if hold["go"]:
        result = data["fresh"]
        results["fresh_comparisons"] = check_panel(
            result, read(OUT / "fresh_decisions.json"), hold
        )
        labels = read(OUT / "fresh_outcomes.json")
        tally = Counter(row["status"] for row in labels)
        require(tally == result["counts"], "simulator status count differs")
        enough = (
            (tally["valid"] + tally["censored"]) / len(hold["plan"]) >= 0.95
            and result["coverage"]["menus"] >= 0.9
            and result["coverage"]["draws"] == len(hold["draws"])
        )
        paired = result["comparisons"][hold["reference"]]
        passed = (
            enough
            and paired["dS_lo"]["one_sided_lo"] > -5
            and paired["dV_lo"]["mean"] >= 3
            and paired["dV_lo"]["one_sided_lo"] > 0
            and paired["chosen_breach_bootstrap_bounds"] is not None
            and paired["chosen_breach_bootstrap_bounds"][0] >= -5
        )
        decision = (
            "SUPPORTED_SELECTIVE_POLICY"
            if passed
            else "COMPLETE_MECHANISM_ONLY"
            if enough
            else "LIMITED_EVIDENCE"
        )
        require(decision == data["verdict"], "independent joint decision differs")
        results["verified_verdict"] = decision
    save(OUT / "audit_statistics.json", {"status": "PASS", **results})
    print(results, flush=True)


if __name__ == "__main__":
    main()
