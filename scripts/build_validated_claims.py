"""Build results/source/validated_claims.json from deposited receipts (Step 10)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/source/validated_claims.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def claim(**kwargs):
    return kwargs


def main():
    fair = json.loads((ROOT / "results/verification/fair_campaign_receipt.json").read_text(encoding="utf-8"))
    step8 = json.loads((ROOT / "results/verification/step8_physical_receipt.json").read_text(encoding="utf-8"))
    unit = json.loads((ROOT / "results/verification/unit_correction.json").read_text(encoding="utf-8"))
    life = fair["lifecycle_clusters"]["ratios_vs_index_topk"]
    r1 = step8["by_scope"]["rank1"]
    r2 = step8["by_scope"]["rank2"]
    claims = [
        claim(
            id="units_wh_export",
            statement="Decisive exports use physical Wh with ticks_per_wh=10",
            value=unit.get("ticks_per_wh"),
            unit="ticks_per_wh",
            cohort="decisive Wh migration",
            comparison="original ticks vs *_wh exports",
            source="results/verification/unit_correction.json",
            source_sha256=sha(ROOT / "results/verification/unit_correction.json"),
            scope="R1 corrected; originals byte-identical",
        ),
        claim(
            id="historical_1_5x_goal",
            statement="Local full-pipeline paired ratio missed the frozen 1.5× goal",
            value=1.02,
            unit="ratio baseline/DART-EV interval retained separately",
            uncertainty="[0.85, 94.80]",
            cohort="historical local online clusters",
            comparison="full rebuild / DART-EV",
            source="results/source/prior/ratios.csv",
            scope="negative endpoint retained; not buried",
        ),
        claim(
            id="fair_lifecycle_vs_demand",
            statement="Sealed lifecycle totals beat demand-driven on 24 scenario clusters",
            value=life["demand-driven"]["median"],
            unit="paired ratio baseline/DART-EV",
            uncertainty={"p90": life["demand-driven"]["p90"],
                         "wins": life["demand-driven"]["wins_gt1"],
                         "n": life["demand-driven"]["n"]},
            cohort="fair campaign lifecycle_cluster",
            comparison="demand-driven / index-topk",
            numerator="demand-driven lifecycle_total_ms",
            denominator="index-topk lifecycle_total_ms",
            source="results/verification/fair_campaign_receipt.json",
            source_sha256=sha(ROOT / "results/verification/fair_campaign_receipt.json"),
            scope="scenario_on_shared_historical_model; conditional benefit",
        ),
        claim(
            id="fair_lifecycle_vs_rebuild",
            statement="Lifecycle totals near parity versus full rebuild",
            value=life["index-rebuild"]["median"],
            unit="paired ratio",
            uncertainty={"wins": life["index-rebuild"]["wins_gt1"],
                         "losses": life["index-rebuild"]["losses"],
                         "n": life["index-rebuild"]["n"]},
            cohort="fair campaign lifecycle_cluster",
            comparison="index-rebuild / index-topk",
            source="results/verification/fair_campaign_receipt.json",
            source_sha256=sha(ROOT / "results/verification/fair_campaign_receipt.json"),
            scope="not a general rebuild replacement claim",
        ),
        claim(
            id="fair_resource_limits",
            statement="Expected long-horizon builds hit resource limits",
            value=fair["jobs_resource_limit"],
            unit="jobs",
            numerator=fair["jobs_resource_limit"],
            denominator=fair["jobs_total"],
            cohort="fair campaign",
            comparison="resource_limit vs unreachable",
            source="results/verification/fair_campaign_receipt.json",
            scope="caps are failures to complete, not inaccessible sites",
        ),
        claim(
            id="step8_rank1_errors",
            statement="Step 8 rank-1 selected witnesses MedAE",
            value={"arrival_s": r1["errors"]["arrival_s"]["medae"],
                   "margin_wh": r1["errors"]["margin_wh"]["medae"]},
            unit="s and Wh",
            cohort="step8 rank1",
            numerator=r1["valid"],
            denominator=r1["planned"],
            comparison="predicted vs SUMO experienced",
            source="results/verification/step8_physical_receipt.json",
            source_sha256=sha(ROOT / "results/verification/step8_physical_receipt.json"),
            scope="paired demand draws; timely by indexed horizon construction",
        ),
        claim(
            id="step8_rank2_false_feasible",
            statement="Step 8 rank-2 false feasible among predicted feasible",
            value=r2["classification"]["joint"]["false_feasible_given_predicted_feasible"],
            unit="rate FP/(TP+FP)",
            numerator=r2["classification"]["joint"]["fp"],
            denominator=r2["classification"]["joint"]["tp"] + r2["classification"]["joint"]["fp"],
            cohort="step8 rank2",
            comparison="joint feasibility",
            source="results/verification/step8_physical_receipt.json",
            scope="reported; not hidden; same initial state alternatives",
        ),
        claim(
            id="step8_deadline_late_class",
            statement="Near-deadline stress produces actual late arrivals",
            value=step8["late_class_support"]["actual_late"],
            unit="probes",
            numerator=step8["late_class_support"]["actual_late"],
            denominator=step8["late_class_support"]["rank1_deadline_valid"],
            cohort="step8 rank1_deadline",
            comparison="actual_time vs stressed budget",
            source="results/verification/step8_physical_receipt.json",
            scope="separate question from indexed timely prediction",
        ),
        claim(
            id="verdict",
            statement="Campaign scientific verdict",
            value=fair["verdict"],
            unit="categorical",
            cohort="steps 4–9 combined with fair campaign primary",
            comparison="exact method practical value",
            source="results/verification/fair_campaign_receipt.json",
            scope="EXACT_METHOD_CONDITIONAL_BENEFIT; physical validation separate; no field safety claim",
        ),
    ]
    payload = {
        "schema": 1,
        "kind": "validated_claims",
        "manuscript_updated": False,
        "ratio_direction": "baseline_elapsed / dart_ev_elapsed (larger favors DART-EV)",
        "claims": claims,
    }
    OUT.write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))
    print("wrote", OUT, "claims", len(claims))


if __name__ == "__main__":
    main()
