"""Render the scientific decision record from fixed results and audit evidence."""

from __future__ import annotations

from collections import Counter

from dart_ev.stage7.common import OUTPUT, ROOT, read, require


def fmt(number, precision=2):
    return "unidentified" if number is None else f"{number:.{precision}f}"


def endpoints(values):
    return "[" + ", ".join(fmt(x) for x in values) + "]" if values else "unidentified"


def verdict(primary, lock, diagnostics, ablations):
    effect=primary["exact"]
    low,high=primary["bounds"]
    enough=primary["run_coverage"]>=lock["coverage"]["minimum_run"] and +        min(primary["coverage"].values())>=lock["coverage"]["minimum_oracle"] and len(primary["rows"])==len(lock["test"])
    if not enough or (not effect and (low<=0<=high or low<=30<=high)):
        return "LIMITED_EVIDENCE"
    lo,hi=effect.get("t95",(None,None))
    support=[row["Conservative lower (s)"] for row in ablations
             if row["Comparator"] in ("historical-risk","fixed-risk")]
    risk_bound=diagnostics["decision"]["reserve_difference_bounds_pp"]
    if lo is not None and lo>0 and min(support,default=0)>=0 and risk_bound[0]>-5:
        return "SUPPORTED_INCREMENTAL_METHOD"
    if diagnostics["physical"]["repeated_threshold_met"]:
        return "SUPPORTED_MECHANISM_ONLY"
    if hi is None or hi>=30:
        return "LIMITED_EVIDENCE"
    return "NO_INCREMENTAL_BENEFIT"


def main():
    primary,lock,fit,diagnostics,audit=(read(OUTPUT/name) for name in
        ("primary.json","lock.json","fitted.json","diagnostics.json","independent_audit.json"))
    pcols,ablations=(read(OUTPUT/"tables"/(table+".json")) for table in ("T05_primary_decision","T06_ablations"))
    require(audit["result"]=="PASS" and audit.get("raw_witnesses",0)>0 and primary["lock_id"]==lock["lock_id"],
            "the final decision requires the independent raw and compact audit")
    clean=read(OUTPUT/"clean-reproduction.json")
    raw=read(OUTPUT/"raw_archive.json")
    require(clean["status"]=="PASS" and raw["members"]>0,"the final decision requires checked reproducibility evidence")
    baseline,proposal=(next(r for r in pcols if r["Policy"]==name) for name in (fit["baseline"],"proposed"))
    effect=primary["exact"]
    chosen=verdict(primary,lock,diagnostics,ablations)
    corridor=diagnostics["corridor"]
    relative_change=corridor["median_relative_speed_change"]
    result=[
        "# Stage 7 scientific decision",
        "",
        f"**{chosen}**",
        "",
        f"The validation-locked comparator was **{fit['baseline']}**. The primary SOC band was "
        +", ".join(f"{x*100:g}%" for x in fit["band"])+f". The U2 comparison included {len(primary['rows'])} independent "
        "synthetic demand and behavior draws. Positive baseline-minus-proposed effects favor the proposed policy.",
        "",
        (f"The paired loss effect was **{fmt(effect.get('mean'))} s** with a 95% paired t interval of "
        f"**{endpoints(effect.get('t95'))} s** and a whole-draw bootstrap interval of "
        f"**{endpoints(effect.get('bootstrap95'))} s**. The outcome identification bounds were "
        f"**{endpoints(primary['bounds'])} s**. The loss interpretation scale was 30 s."),
        "",
    ]
    if effect:
        result.extend([(f"Across draws, the effect SD was {fmt(effect['sd'])} s and the median was "
                       f"{fmt(effect['median'])} s. There were {effect['wins']} favorable draws, "
                       f"{effect['ties']} ties and {effect['losses']} unfavorable draws."),""])
    else:
        between=primary.get("uncertain_effect_intervals") or {}
        result.extend([(f"The endpoint sampling envelope was {endpoints(between.get('bootstrap_envelope'))} s. "
                       "The common complete-oracle sensitivity is in the primary data file."),""])
    result.extend([
        (f"The comparator's all-request capped loss fell within {endpoints([baseline['loss_lower_s'],baseline['loss_upper_s']])} s, "
        f"and proposed loss within {endpoints([proposal['loss_lower_s'],proposal['loss_upper_s']])} s. "
        f"Verified safe arrival shares were {fmt(baseline['safe_pct'])}% and {fmt(proposal['safe_pct'])}%, respectively. "
        f"Abstention shares were {fmt(baseline['abstain_pct'])}% and {fmt(proposal['abstain_pct'])}%. "
        f"The all-request reserve breach contrast bounds were {endpoints(diagnostics['decision']['reserve_difference_bounds_pp'])} pp. "
        f"The policies chose different routes or abstention in {diagnostics['decision']['changed_top_choice']} of "
        f"{diagnostics['decision']['menu_pairs']} matched primary menus. "
        "[Primary table](../../results/stage7/tables/T05_primary_decision.md)"),
        "",
        f"The evaluation ledger has {sum(primary['counts'].values())} planned replays, with "
        +", ".join(f"{count} {name}" for name,count in sorted(Counter(primary["counts"]).items()))
        +f". Valid or verified-censored coverage was {100*primary['run_coverage']:.2f}%. Complete oracle coverage was "
        +", ".join(f"{100*x:.2f}% in {arm}" for arm,x in primary["coverage"].items())+".",
        "",
        (f"At the causal cutoff the U2 corridor's median paired relative speed change was "
         f"{fmt(None if relative_change is None else 100*relative_change)}%. "
         f"A decline of at least 20% occurred in {corridor['draws_below_minus_20pct']} of "
         f"{corridor['valid_paired_speed']} draws with observed speed in both arms. "
         "[Paired cutoff observations](../../results/stage7/figure_data/matched_eval_corridor.csv)"),
        "",
        (f"Of {diagnostics['physical']['matched_route_draws']} valid R/U2 route pairs, "
        f"{diagnostics['physical']['primary_band_changed_routes']} shifted peak demand by at least 2 Wh and changed "
        f"reserve feasibility in the primary band. The exposed changes covered "
        f"{diagnostics['physical']['exposed_changed_draws']} draws and {diagnostics['physical']['exposed_changed_origins']} origins. "
        "[Matched physical data](../../results/stage7/figure_data/matched_energy_and_time.csv)"),
        "",
        (f"The separate implementation rebuilt {audit['decisions_verified']} decisions and checked "
        f"{audit['raw_witnesses']} raw route witnesses. A clean checkout regenerated "
        f"{clean['checked_table_and_source_files']} table/source files and {clean['checked_figure_files']} plotted assets and "
        f"executed {clean['fresh_sumo_runs']} deterministic SUMO cases. The local archive verified "
        f"{raw['members']} member SHA-256 digests. [Reproduction evidence](REPRODUCIBILITY.md)"),
        "",
        ("The inference conditions on the synthetic demand generator, fixed network, candidate menus, one request time, U2 geometry "
        "and the representative EV model. Different choices may produce different post-decision traffic. The observed physical "
        "changes cannot by themselves isolate speed, auxiliary load, queues, junctions, vehicle interactions, randomness or teleport effects. "
        "The parking/street endpoints represent access to site proxies. Field calibration, charging service and population-level reliability remain outside the evidence."),
        "",
        ("[Results index](RESULTS_INDEX.md) · [Figures and sources](FIGURE_INDEX.md) · [Ablations](../../results/stage7/tables/T06_ablations.md) "
        "· [Robustness](../../results/stage7/tables/T07_robustness.md)"),
    ])
    (ROOT/"reports/stage7/FINAL_DECISION.md").write_text("\n".join(result)+"\n",encoding="utf-8",newline="\n")
    print(chosen,flush=True)


if __name__=="__main__":
    main()
