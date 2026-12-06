"""Independently reconcile the principal manuscript values and deposit inventory.

Beyond checksum equality (canonical bytes, dart_ev.release_integrity), this
verifier recomputes the manuscript values from per-case records, reconciles
the corrected Wh decisive exports field by field against the immutable
tick originals (dart_ev.realism.unit_audit), recomputes the part-3 menu
statistics and the fresh-process Cartesian product from row payloads, and
pins the reconciled counts (21 comparable cells = 15 positive / 6 zero,
160 coverage cells, 5 misses in one group, 0 refreshed misses, 120 fresh
workers with witness replays split executed / failed / not-applicable).
"""

from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys


ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"results/source"
sys.path.insert(0,str(ROOT/"src"))

from dart_ev.release_integrity import (check_fresh_product,load_manifest,
                                       recompute_wh_part3,verify_manifest)
from dart_ev.incremental.schema import digest
from dart_ev.realism.unit_audit import verify_repository as verify_units


def load(path):
    return json.loads(path.read_bytes())


def release_lock_amendment():
    lock = load(ROOT/"configs/release.lock.json")
    amend = load(ROOT/"configs/release_active_amendment_01.json")
    assert amend["parent_lock_path"] == "configs/release.lock.json"
    assert amend["parent_lock_sha256"] == digest(lock)
    changed = amend["approved_changed_inputs"]
    assert set(changed) == {
        "src/dart_ev/realism/online.py",
        "src/dart_ev/realism/release_study.py",
    }
    for path, row in changed.items():
        assert lock["inputs"][path] == row["old_sha256"]
        current = hashlib.sha256((ROOT/path).read_text(
            encoding="utf-8").encode("utf-8")).hexdigest()
        assert current == row["new_sha256"]
    return {"active_amendment_changed_inputs": len(changed)}


def earlier():
    with (SOURCE/"prior/route_cases.csv").open(encoding="utf-8",newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["status"]=="valid" and r["scope"]=="fixed"]
    fixed = {}
    summary = {}
    digits = {"old":(1,0),"historical_motion":(0,1)}
    for method,precision in digits.items():
        cases = [r for r in rows if r["method"]==method]
        fixed[method] = {r["case"] for r in cases}
        if len(fixed[method])!=len(cases):
            raise AssertionError("duplicate matched physical case")
        counts=Counter((r["pred_joint"],r["actual_joint"]) for r in cases)
        metrics=[median(abs(float(r["pred_"+k])-float(r["actual_"+k])) for r in cases)
                 for k in ("arrival_s","margin_wh")]
        joint=", ".join(str(counts[a,b]) for a,b in [("True","True"),("True","False"),("False","False"),("False","True")])
        summary[method]=[f"{value:,.{places}f}" for value,places in zip(metrics,precision)] + [joint]
    assert fixed["old"]==fixed["historical_motion"] and len(fixed["old"])==144
    return summary


def new():
    plans = load(SOURCE/"release_forecasts.json")["evidence"]
    pred = {x["id"]:x for x in plans["predictions"]}
    physical = load(SOURCE/"release_outcomes.json")["results"]
    checked=load(ROOT/"results/verification/physical_readback.json")["readbacks"]
    independent={r["case"]:r for r in checked}
    valid=[r for r in physical if r["status"]=="valid" and r["scope"]=="index"]
    counts=Counter()
    errors={"arrival":[],"margin":[]}
    for row in valid:
        measured=independent[row["id"]]
        y=pred[row["id"]]
        budget=row["deadline_s"]-row["issue_s"]
        errors["arrival"].append(abs(measured["arrival_s"]-y["elapsed_s"]))
        errors["margin"].append(abs(measured["minimum_wh"]-y["min_wh"]))
        counts[y["elapsed_s"]<=budget and y["min_wh"]>=1340,
               measured["arrival_s"]<=budget and measured["minimum_wh"]>=1340]+=1
    return {"NewArrival":f"{median(errors['arrival']):.1f}","NewMargin":f"{median(errors['margin']):.1f}",
            "NewValid":len(valid),"NewTP":counts[True,True],"NewFP":counts[True,False],
            "NewTN":counts[False,False],"NewFN":counts[False,True]}


def timings():
    all_jobs=load(SOURCE/"release_timings.json")
    jobs=[r for r in all_jobs["rows"] if r["status"]=="ok"]
    index={(j["case"]["draw"],j["repeat"],j["method"],r["phase"]):r
           for j in jobs for r in j["phases"] if r["status"]=="ok"}
    paired=defaultdict(list)
    local=[]
    for (draw,rep,method,name),repair in index.items():
        if method!="DART-EV" or (draw,rep,"FULL-K",name) not in index:
            continue
        full=index[draw,rep,"FULL-K",name]
        scope="broad" if name=="recent observations" else "local"
        paired[scope,draw,"pipeline"].append(full["pipeline_ms"]/repair["pipeline_ms"])
        paired[scope,draw,"patch"].append(full["index_ms"]/repair["index_ms"])
        if scope=="local":
            local.append((repair,full))
    def headline(scope,endpoint):
        return f"{median(median(v) for (s,_,e),v in paired.items() if s==scope and e==endpoint):.2f}"
    return {"LocalRatio":headline("local","pipeline"),"LocalPatchRatio":headline("local","patch"),
            "BroadRatio":headline("broad","pipeline"),"LocalPairs":len(local),
            "NoOpPairs":sum(a["changed_arcs"]==0 for a,_ in local),
            "LocalRepairMs":f"{median(a['pipeline_ms'] for a,_ in local):.2f}",
            "LocalFullMs":f"{median(b['pipeline_ms'] for _,b in local):.2f}",
            "BenchmarkJobs":len(jobs)}


def decisive():
    unit=verify_units(SOURCE)
    assert not unit["errors"],unit["errors"][:3]
    errors,part3=recompute_wh_part3(load(SOURCE/"decisive_rows_wh.json"),
                                    load(SOURCE/"decisive_summary_wh.json"))
    assert not errors,errors
    assert part3["counts"]=={"first_positive":15,"first_zero":6},part3["counts"]
    assert part3["coverage_cells"]==160 and part3["menu_below_exact_cells"]==5
    assert part3["miss_groups"]==["1499531393|restriction|static"],part3["miss_groups"]
    assert part3["refreshed_misses"]==0
    errors,fresh=check_fresh_product(load(SOURCE/"decisive_fresh_rows.json"))
    assert not errors,errors
    sealed=load(SOURCE/"decisive_summary.json")["part1_fresh_process"]
    assert sealed["signature_mismatch_cells"]=={} and fresh["signature_mismatch_cells"]==0
    assert sealed["witness_replays_ok"] is True and fresh["witness_replays"]["failed"]==0
    assert abs(sealed["peak_rss_mib_max"]-fresh["peak_rss_mib_max"])<0.05
    return {"fresh_workers":fresh["workers"],"witness_replays":fresh["witness_replays"],
            "decisive_gap_wh":[part3["gap_first_wh"]["median"],part3["gap_first_wh"]["max"]]}


def correctness():
    receipt=load(ROOT/"results/verification/correctness_receipt.json")
    assert receipt["mismatch_total"]==0,receipt["mismatches"][:3]
    abstract,online=receipt["abstract"],receipt["online"]
    assert abstract["graphs"]>=60 and abstract["threshold_checks"]>0
    assert abstract["witness_replays_executed"]>0 and abstract["demand_checks"]>0
    assert online["revisions"]>=40 and online["slow_checks"]>0
    return {"correctness_mismatches":0,
            "stress_witness_replays":abstract["witness_replays_executed"],
            "stress_threshold_checks":abstract["threshold_checks"]}


def menu_diagnostic():
    receipt=load(ROOT/"results/verification/menu_repricing.json")
    assert all(receipt["validation_against_deposit"].values())
    assert receipt["refreshed_replay_vs_graph_pricing_match"] is True
    assert receipt["denominators"]["battery_cells"]==5
    return {"menu_miss_cells":receipt["miss_cells_of_5"],
            "menu_corrected_gap_wh":receipt["corrected_static"]["gap_first"]["wh"]}


def benchmark_freeze():
    smoke=load(ROOT/"results/verification/benchmark_smoke.json")
    lock=load(ROOT/"configs/review_benchmark.lock.json")
    assert smoke["synthetic_smoke"]["cross_check_mismatches"]==[]
    assert lock["preflight_summary"]["synthetic_smoke_mismatches"]==0
    assert lock["preflight_summary"]["cells_ok"]>=8
    assert lock["status"] in {"frozen-awaiting-step-7","executed-step-7"}
    return {"benchmark_preflight_ok":lock["preflight_summary"]["cells_ok"],
            "benchmark_preflight_caps":lock["preflight_summary"]["cells_resource_limit"],
            "benchmark_legal_origins":lock["preflight_summary"]["legal_origin_edges"],
            "benchmark_lock_status":lock["status"]}


def fair_campaign():
    receipt=load(ROOT/"results/verification/fair_campaign_receipt.json")
    assert receipt["jobs_total"]==108
    assert receipt["jobs_ok"]+receipt["jobs_resource_limit"]==108
    assert receipt["mismatch_total"]==0
    life=receipt["lifecycle_clusters"]["ratios_vs_index_topk"]["demand-driven"]
    # Historical sealed numbers remain recoverable, but Package 1 marks them
    # invalid as equal-service evidence pending corrected confirmatory timing.
    assert life["n"]==24 and life["wins_gt1"]==24 and life["median"]>1 and life["p90"]>1
    assert receipt["verdict"]=="EXACT_METHOD_CONDITIONAL_BENEFIT"
    assert receipt["ratio_direction"].startswith("baseline_elapsed")
    amendment=load(ROOT/"results/verification/fair_campaign_timing_amendment.json")
    assert amendment["status"]=="INVALID_AS_EQUAL_SERVICE_EVIDENCE"
    assert amendment["invalidated_ratios"]["lifecycle_vs_demand_driven_median"]==1.239
    assert amendment["invalidated_ratios"]["lifecycle_vs_forward_median"]==2.119
    return {"fair_jobs_ok":receipt["jobs_ok"],"fair_caps":receipt["jobs_resource_limit"],
            "fair_lifecycle_demand_median":life["median"],"fair_verdict":receipt["verdict"],
            "fair_lifecycle_equal_service_status":amendment["status"]}


def package2_campaign():
    receipt=load(ROOT/"results/verification/package2_campaign_receipt.json")
    assert receipt["jobs_total"]==114
    assert receipt["jobs_ok"]==114
    assert receipt["jobs_resource_limit"]==0
    assert receipt["mismatch_total"]==0
    assert receipt["timing_contract"]=="package1-corrected-v1"
    ratios=receipt["lifecycle_designs"]["ratios_vs_index_topk"]
    # Fresh-graph demand remains a strong secondary comparator.
    life=ratios["demand-driven"]
    assert life["n"]==48 and life["wins_gt1"]>=46 and life["median"]>1 and life["p90"]>1
    # Primary equal-service comparator: demand on a maintained graph.
    maintained=ratios["demand-maintained"]
    assert maintained["n"]==48
    design=receipt["lifecycle_designs"]["design_level_ratios_vs_index_topk"]["demand-maintained"]
    assert design["n"]==16
    assert receipt["lifecycle_designs"]["unique_designs"]==16
    # Honest outcome: no clear lifecycle advantage once graph reuse is shared.
    assert receipt["verdict"]=="EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE"
    assert maintained["median"]<=1 or maintained["p90"]<=1
    comp=receipt["compression"]["by_S_k2"]
    assert comp["3"]["label_reduction_median"]==0.0
    assert comp["100"]["label_reduction_median"]>0.7
    assert comp["100"]["S_x_median_of_medians"]==6.0
    long=receipt["long_revision"]["sparse_local_U1"]
    assert long["ratio_rebuild_over_repair_median"]>3
    assert long.get("amendment")=="long-revision-demand-maintained-v1"
    long_life=receipt["long_revision_lifecycle_ratios_vs_index_topk"]["demand-maintained"]
    assert long_life["n"]==12 and long_life["median"]>1 and long_life["wins_gt1"]==12
    assert receipt["superseded_step7_equal_service_ratios"]=="INVALID_AS_EQUAL_SERVICE_EVIDENCE"
    return {"package2_jobs_ok":receipt["jobs_ok"],
            "package2_demand_median":life["median"],
            "package2_demand_maintained_median":maintained["median"],
            "package2_design_maintained_median":design["median"],
            "package2_long_demand_maintained_lifecycle_median":long_life["median"],
            "package2_verdict":receipt["verdict"],
            "package2_S100_reduction":comp["100"]["label_reduction_median"]}


def step8_physical():
    receipt=load(ROOT/"results/verification/step8_physical_receipt.json")
    assert receipt["overall"]["valid"]==36
    assert receipt["rank_sites_all_distinct"] is True
    assert receipt["raw_readbacks"]==36
    r2=receipt["by_scope"]["rank2"]["classification"]["joint"]
    assert r2["fp"]==4  # reported false-feasible; must not disappear
    late=receipt["late_class_support"]
    assert late["actual_late"]>=1
    assert receipt["reserve_buffer"]["status"]=="deferred"
    return {"step8_valid":36,"step8_rank2_fp":r2["fp"],"step8_actual_late":late["actual_late"]}


def package3_physical():
    receipt=load(ROOT/"results/verification/package3_physical_receipt.json")
    assert receipt["verdict"]=="PACKAGE3_PHYSICAL_COMPLETE"
    assert receipt["overall"]["valid"]==56
    assert receipt["raw_readbacks"]==56
    assert receipt["same_soc_contract_ok"] is True
    assert receipt["step8_unchanged"] is True
    assert receipt["predictor"]["method"]=="historical_motion"
    assert receipt["predictor"]["change"]=="none"
    assert receipt["reserve_buffer"]["status"]=="deferred"
    assert receipt["rank2_same_soc_arrival_medae_s"]==63.0
    assert receipt["rank2_same_soc_reserve_fp"]==0
    r2=receipt["by_scope"]["rank2_same_soc"]["classification"]["joint"]
    assert r2["fp"]==0 and r2["valid"]==16
    # Step 8 failures must remain recoverable and not silently erased.
    step8=load(ROOT/"results/verification/step8_physical_receipt.json")
    assert step8["by_scope"]["rank2"]["classification"]["joint"]["fp"]==4
    return {"package3_valid":56,"package3_rank2_fp":0,
            "package3_rank2_medae":receipt["rank2_same_soc_arrival_medae_s"]}


def validated_claims():
    payload=load(ROOT/"results/source/validated_claims.json")
    assert payload["manuscript_updated"] is False
    assert len(payload["claims"])>=8
    ids={c["id"] for c in payload["claims"]}
    assert {"fair_lifecycle_vs_demand","historical_1_5x_goal","step8_rank2_false_feasible",
            "package2_lifecycle_vs_demand","package2_lifecycle_vs_demand_maintained",
            "package2_long_lifecycle_vs_demand_maintained",
            "verdict","package3_rank2_same_soc",
            "package3_panel_complete"}<=ids
    by={c["id"]:c for c in payload["claims"]}
    assert by["fair_lifecycle_vs_demand"]["evidence_status"]=="INVALID_AS_EQUAL_SERVICE_EVIDENCE"
    assert by["fair_lifecycle_vs_rebuild"]["evidence_status"]=="INVALID_AS_EQUAL_SERVICE_EVIDENCE"
    assert by["historical_1_5x_goal"]["value"]==1.02
    assert by["package2_lifecycle_vs_demand"]["evidence_status"]=="ACTIVE"
    assert by["verdict"]["value"]=="EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE"
    assert by["package2_lifecycle_vs_demand_maintained"]["value"]==0.9783
    assert by["package2_lifecycle_vs_demand_maintained"]["uncertainty"]["designs"]==16
    assert by["package2_long_lifecycle_vs_demand_maintained"]["value"]==9.03235
    assert by["package2_long_sparse_repair"]["value"]==5.6984
    assert by["package3_rank2_same_soc"]["value"]["reserve_fp"]==0
    assert by["package3_rank2_same_soc"]["value"]["arrival_medae_s"]==63.0
    assert by["package3_panel_complete"]["value"]["valid"]==56
    return {"validated_claims":len(payload["claims"]),
            "fair_lifecycle_claim_status":by["fair_lifecycle_vs_demand"]["evidence_status"],
            "package2_verdict_claim":by["verdict"]["value"],
            "package3_claim_status":by["package3_rank2_same_soc"]["evidence_status"]}


def verify():
    previous=earlier()
    p,c=previous["old"],previous["historical_motion"]
    expected={"BaselineArrival":p[0],"BaselineMargin":p[1],"OldJoint":p[2],"CorrectedArrival":c[0],
              "CorrectedMargin":c[1],"CorrectedJoint":c[2],"PriorValid":144} | new() | timings()
    provided=load(SOURCE/"manuscript_values.json")
    definitions=(SOURCE/"manuscript_values.tex").read_text(encoding="utf-8").splitlines()
    for field,value in expected.items():
        assert value==provided[field] and rf"\newcommand{{\{field}}}{{{value}}}" in definitions, field
    fig=ROOT/"results/figures"
    figures={p.relative_to(fig).as_posix() for p in fig.rglob("*") if p.is_file()}
    assert figures=={
        "CAPTIONS.md","main/F01_study_area.png","main/F02_charging_accessibility.png",
        "main/F03_compression.png","main/F04_computational_performance.png",
        "main/F05_feasibility_validation.png",
    },figures
    tabs=ROOT/"results/tables"
    tables={p.relative_to(tabs).as_posix() for p in tabs.rglob("*") if p.is_file()}
    assert tables=={
        "main/T01_compression.md","main/T02_repeated_revision_performance.md",
        "main/T03_short_workload_comparison.md","main/T04_physical_validation.md",
        "supplementary/ST01_charging_thresholds.md",
        "supplementary/ST02_discretization_and_resource_caps.md",
        "supplementary/ST03_validation_details.md",
    },tables
    captions=(ROOT/"results/figures/CAPTIONS.md").read_text(encoding="utf-8")
    assert captions.count("\n## Figure ")==5 and "F01_method" not in captions
    for phrase in ("600 s deadline","78.8%","101 batches","paired per-repeat ratios",
                   "do not establish reliable positive second-site","© OpenStreetMap contributors"):
        assert phrase in captions,phrase
    results=(ROOT/"results/RESULTS.md").read_text(encoding="utf-8")
    headings=[line for line in results.splitlines() if line.startswith("## ")]
    assert headings==["## 1. Study setting and correctness","## 2. Charging accessibility",
                      "## 3. Compression efficiency","## 4. Computational performance",
                      "## 5. Simulated physical validation","## 6. Limitations"],headings
    assert "INVALID as equal-service evidence" in results
    performance=(tabs/"main/T02_repeated_revision_performance.md").read_text(encoding="utf-8")
    assert all(f"{v}×" in performance for v in ("9.70","10.40","8.16","1.49"))
    short=(tabs/"main/T03_short_workload_comparison.md").read_text(encoding="utf-8")
    assert all(v in short for v in ("0.955× | 6/16","1.784× | 16/16","3.263× | 16/16","0.913× | 4/16","0.878× | 3/16"))
    compression=(tabs/"main/T01_compression.md").read_text(encoding="utf-8")
    assert all(f"| {v}% |" in compression for v in ("0.0","14.8","38.0","63.6","78.8"))
    manifest=load_manifest(ROOT)
    errors=verify_manifest(ROOT,manifest)
    assert not errors,errors[:3]
    extra=(decisive() | correctness() | menu_diagnostic() | benchmark_freeze()
           | fair_campaign() | package2_campaign() | step8_physical()
           | release_lock_amendment()
           | package3_physical() | validated_claims())
    print(json.dumps({"independent_manuscript_values":len(expected),
                      "checksummed_files":len(manifest["files"]),
                      "figures":5,"tables":7,"fixed_matched_routes":144,
                      "new_selected_routes":expected["NewValid"],
                      "timed_workers":expected["BenchmarkJobs"]} | extra,sort_keys=True))


if __name__=="__main__":
    verify()
