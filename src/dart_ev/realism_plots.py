"""Scientific figures for the corrected traffic and energy experiments."""

from collections import Counter
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, NullFormatter

from dart_ev.realism_report import group

BLUE="#14749c"
ORANGE="#b9542a"
GREEN="#25785b"
PURPLE="#80649e"
GRAY="#647584"
LIGHT="#cdd8df"
DISPLAY={"historical_motion":"History + motion","recent_motion":"Recent + motion","old":"Old field",
         "free_distance":"Free + distance","historical_distance":"History + distance","recent_reset":"Recent + reset"}


def save(out, key, fig):
    folder=out/"figures"
    folder.mkdir(parents=True,exist_ok=True)
    fig.savefig(folder/(key+".png"),dpi=300,facecolor="white")
    fig.savefig(folder/(key+".pdf"),metadata={"CreationDate":None,"ModDate":None})
    plt.close(fig)


def algorithm(out):
    fig,ax=plt.subplots(figsize=(8.9,2.35),layout="constrained")
    ax.set(xlim=(0,1),ylim=(0,1))
    ax.axis("off")
    labels=["Historical and causal\nmovement profiles","Finite time graph\nwith signed Wh","Distinct charging site\nthresholds and witnesses","Query or repair\nafter validated edits"]
    for i,text in enumerate(labels):
        here=.125+i*.25
        ax.text(here,.55,text,ha="center",va="center",color="white" if i==2 else "#172532",
                bbox={"boxstyle":"round,pad=.65","fc":BLUE if i==2 else "#e5eff5","ec":BLUE})
        if i:
            ax.annotate("",xy=(here-.105,.55),xytext=(here-.145,.55),
                        arrowprops={"arrowstyle":"->","color":GRAY,"lw":1.8})
    ax.annotate("changed site/threshold signatures",xy=(.40,.28),xytext=(.87,.28),va="center",ha="right",
                arrowprops={"arrowstyle":"->","color":ORANGE,"lw":1.4},color=ORANGE)
    ax.set_title("From causal forecast to exact discrete routing",loc="left",weight="bold")
    save(out,"F01_algorithm",fig)


def network(out,geo):
    fig,ax=plt.subplots(figsize=(7.5,7.4),layout="constrained")
    shapes={edge:[(x/1000,y/1000) for x,y in path] for edge,path in geo["shapes"].items()}
    ax.add_collection(LineCollection(shapes.values(),colors="#a8bac7",linewidths=.43,label="Passenger roads"))
    marks=[]
    for i,(key,event) in enumerate(sorted(geo["corridors"].items())):
        color=(ORANGE,PURPLE)[i]
        ax.add_collection(LineCollection([shapes[edge] for edge in event["edges"]],colors=color,linewidths=4,zorder=4))
        marks.append(Line2D([0],[0],color=color,lw=3,label=f"Restriction {key}"))
    for i,key in enumerate(geo["origins"],1):
        x,y=shapes[key][0]
        ax.scatter(x,y,color=BLUE,s=34,zorder=5,edgecolor="white",linewidth=.4)
        ax.annotate(f"O{i}",(x,y),xytext=(5,3),textcoords="offset points",color=BLUE,fontsize=8)
    for station in geo["stations"]:
        x,y=(point/1000 for point in station["xy"])
        ax.scatter(x,y,marker="^",color=GREEN,s=65,zorder=5,edgecolor="white",linewidth=.5)
    a,b,c,d=[p/1000 for p in geo["bounds"]]
    ax.set(xlim=(a-.08,c+.08),ylim=(b-.12,d+.12),aspect="equal",xlabel="Grid easting (km)",ylabel="Grid northing (km)")
    ax.annotate("N",xy=(c-.17,d-.38),xytext=(c-.17,d-.81),ha="center",weight="bold",
                arrowprops={"arrowstyle":"->","color":"#263747"})
    ax.plot([a+.14,a+1.14],[b+.17,b+.17],color="#263747",lw=2)
    ax.text(a+.64,b+.23,"1 km",ha="center",va="bottom",fontsize=8)
    marks += [Line2D([0],[0],marker="o",ls="",color=BLUE,label="Origin"),
              Line2D([0],[0],marker="^",ls="",color=GREEN,label="Street-access proxy")]
    ax.legend(handles=marks,loc="upper left",bbox_to_anchor=(1.02,1),frameon=False)
    ax.set_title(f"Casablanca-SUMO v2.2 footprint\n{geo['n_roads']:,} of {geo['full_passenger_roads']:,} passenger roads",
                 loc="left",weight="bold")
    save(out,"F02_network",fig)


def traffic(out,data,active):
    fig,(left,right)=plt.subplots(1,2,figsize=(9.7,3.7),layout="constrained")
    for dataset,color in (("Waze OD",BLUE),("Waze endpoints inside",GREEN)):
        rows=[r for r in data["waze_hourly"] if r["day"]=="Monday" and r["dataset"]==dataset]
        left.plot([r["hour"] for r in rows],[r["median_kmh"] for r in rows],"o-",color=color,ms=2.7,label=dataset)
    left.set(xlabel="Workbook clock hour (Monday)",ylabel="Median OD speed (km/h)",title="(a) Observed OD estimates")
    left.legend(frameon=False,fontsize=8)
    fixed=[r for r in data["route_cases"] if r["scope"]=="fixed" and r["status"]=="valid" and r["method"]==active]
    labels=[]
    for i,((condition,issue), rows) in enumerate(sorted(group(fixed,lambda r:(r["condition"],r["issue_s"])).items())):
        labels.append(f"{condition.replace('_hour','')}\n{issue} s\n(n={len(rows)})")
        for component,color,offset,legend in (("actual",BLUE,-.13,"SUMO"),("pred",ORANGE,.13,"Forecast")):
            speeds=[r["metres"]*3.6/r[component+"_arrival_s"] for r in rows]
            right.scatter([i+offset],[median(speeds)],color=color,label=legend if i==0 else None)
            from dart_ev.realism.statistics import percentile
            right.plot([i+offset]*2,[percentile(speeds,.25),percentile(speeds,.75)],color=color)
    right.set(xticks=range(len(labels)),xticklabels=labels,ylabel="Route-average speed (km/h)",
              title="(b) Matched simulated routes",xlabel="Synthetic condition and issue")
    right.legend(frameon=False,fontsize=8)
    save(out,"F03_traffic_calibration",fig)


def grids(out,data):
    fig,axes=plt.subplots(2,3,figsize=(11.1,6.35),layout="constrained")
    rows=[r for r in data["grid_summary"] if r["grid_s"]]
    x=[r["grid_s"] for r in rows]
    a,b,c,d,e,f=axes.ravel()
    a.plot(x,[r["padding_median_s"] for r in rows],"o-",color=BLUE,label="Median")
    a.plot(x,[r["padding_p90_s"] for r in rows],"s--",color=ORANGE,label="p90")
    a.axhline(65,lw=.8,color=GRAY,ls=":",label="Tuning p90 target")
    a.set(ylabel="Accumulated padding (s)",title="(a) Fixed 12-route panel")
    a.legend(frameon=False,fontsize=8)
    b.plot(x,[r["arrival_medae_s"] for r in rows],"o-",color=BLUE)
    continuous=next(r for r in data["grid_summary"] if r["grid_s"]==0)
    b.axhline(continuous["arrival_medae_s"],lw=.8,color=GRAY,ls=":",label="Continuous clock")
    b.set(ylabel="Arrival MedAE (s)",title="(b) Against experienced arrival")
    b.legend(frameon=False,fontsize=8)
    c.plot(x,[r["threshold_difference_wh"] for r in rows],"o-",color=GREEN)
    c.set(ylabel="Median absolute difference (Wh)",title="(c) Threshold vs continuous clock")
    for i,r in enumerate(rows):
        completed=r["status"]=="ok"
        d.scatter(r["grid_s"],r["states"],color=BLUE if completed else ORANGE,
                  marker="o" if completed else "x",label="Completed" if i==2 else "State cap" if i==0 else None)
        time=r["cost_state_ms"]+(r["graph_ms"] or 0)+(r["index_ms"] or 0)
        e.scatter(r["grid_s"],time/1000,color=BLUE if completed else ORANGE,marker="o" if completed else "x")
        f.scatter(r["grid_s"],r["process_peak_mib"],color=BLUE if completed else ORANGE,marker="o" if completed else "x")
    d.set(ylabel="Attempted states",title="(d) One-origin, 600 s expansion")
    d.legend(frameon=False,fontsize=8)
    e.set(ylabel="Elapsed build or capped attempt (s)",title="(e) Forecast, graph and index")
    f.set(ylabel="Process peak working set (MiB)",title="(f) Cumulative process peak")
    for ax in axes.ravel():
        ax.set(xticks=x,xlabel="Grid step (s)")
    save(out,"F04_grid_sensitivity",fig)


def energy(out,data,active):
    rows=[r for r in data["route_cases"] if r["status"]=="valid" and r["scope"]=="fixed"]
    fig,axes=plt.subplots(2,3,figsize=(10.9,6.55),layout="constrained")
    for i,key in enumerate(("margin_wh","net_wh","gross_wh","regen_wh")):
        ax=axes.ravel()[i]
        selected=[r for r in rows if r["method"]==active]
        distance=[r for r in rows if r["method"]=="historical_distance"]
        if key in {"net_wh","margin_wh"}:
            ax.scatter([r["pred_"+key] for r in distance],[r["actual_"+key] for r in distance],c=LIGHT,
                       s=13,label="History + distance",alpha=.75)
        ax.scatter([r["pred_"+key] for r in selected],[r["actual_"+key] for r in selected],c=BLUE,
                   s=12,label=DISPLAY[active],alpha=.67)
        limits=ax.get_xlim()+ax.get_ylim()
        ax.plot([min(limits),max(limits)],[min(limits),max(limits)],ls="--",lw=.9,color=GRAY)
        ax.set(title=f"({chr(97+i)}) {key.replace('_wh','').capitalize()} (n={len(selected)})",
               xlabel="Forecast (Wh)",ylabel="Experienced (Wh)")
        if i==0:
            ax.legend(frameon=False,fontsize=7)
    exposed=[r for r in rows if r["method"]==active]
    values=[[1000*r["actual_net_wh"]/r["metres"] for r in exposed],
            [r["net_wh_per_km"] for r in data["measured_ev"]]]
    external=axes.ravel()[4]
    external.boxplot(values,showfliers=True,widths=.55)
    external.set(xticks=[1,2],xticklabels=[f"SUMO\n(n={len(values[0])})",f"VED Leaf\n(n={len(values[1])})"],
                 ylabel="Net battery intensity (Wh/km)",title="(e) External plausibility")
    order=("old","recent_reset",active,"historical_distance")
    styles=("Old","Reset", "Motion","Distance")
    ablation=axes.ravel()[5]
    ablation.boxplot([[abs(r["error_margin_wh"]) for r in rows if r["method"]==m] for m in order],
                     showfliers=True,widths=.55)
    ablation.set(xticks=range(1,5),xticklabels=styles,ylabel="Absolute margin error (Wh)",title="(f) Model ablation")
    save(out,"F05_energy_validation",fig)


def vehicle(out,data,case):
    fig,axes=plt.subplots(2,2,figsize=(9.4,6.05),layout="constrained")
    ticks=data["traces"]
    release=case["issue_s"]
    for ax, (key,y,color) in zip(axes.ravel(), (("speed_mps","Speed (m/s)",BLUE),("accel_mps2","Acceleration (m/s²)",GRAY),
        ("signed_wh","Signed battery (Wh / 1 s)",ORANGE),("battery_wh","Battery energy (Wh)",GREEN))):
        if ticks:
            ax.plot([r["time_s"]-release for r in ticks],[r[key] for r in ticks],color=color,lw=.95,
                    label="SUMO battery" if key=="battery_wh" else None)
        ax.set(xlabel="Seconds since request",ylabel=y)
        ax.axhline(0 if key in {"accel_mps2","signed_wh"} else 1340 if key=="battery_wh" else 0,
                   ls=":" if key=="battery_wh" else "-",color=GRAY,lw=.6,
                   label="5% reserve" if key=="battery_wh" else None)
    ax=axes[1,1]
    w=case["initial_soc"]*26800
    x,y=[0],[w]
    for row in data["forecast_trace"]:
        w-=sum(row["signed_deci_wh"])/10
        x.append(row["clock_s"]-release+sum(row[key] for key in ("external_s","connector_s","request_wait_s","padding_s")))
        y.append(w)
    ax.plot(x,y,color=ORANGE,lw=1.3,label="Forecast at movement exits")
    ax.secondary_yaxis("right",functions=(lambda wh:wh/268,lambda soc:soc*268)).set_ylabel("SOC (%)")
    ax.legend(frameon=False,fontsize=8)
    fig.suptitle(f"Prespecified trip {case['id']} · deadline {case['budget_s']} s",weight="bold")
    save(out,"F06_vehicle_trace",fig)


def feasibility(out,stats):
    fig,((a,b),(c,d))=plt.subplots(2,2,figsize=(10,7.25),layout="constrained")
    rows=[r for r in stats["summaries"] if r["facet"]=="overall"]
    fixed=[row for row in rows if row["scope"]=="fixed"]
    colors=(BLUE,ORANGE,GREEN,PURPLE)
    for i,row in enumerate(fixed):
        base=0
        qty=row["confusion"]["joint"]
        for key,color in zip(("tp","fp","tn","fn"),colors):
            a.barh(i,qty[key],left=base,color=color,height=.64,label=key.upper() if i==0 else None)
            base+=qty[key]
    a.set(yticks=range(len(fixed)),yticklabels=[DISPLAY[r["method"]] for r in fixed],
          xlabel="Fixed routes with both classifications",title="(a) Joint feasibility")
    a.legend(frameon=False,ncol=4,fontsize=8,loc="lower left",bbox_to_anchor=(0,1.09))
    chosen=[row for row in rows if row["scope"]!="fixed"]
    for i,row in enumerate(chosen):
        base=0
        flow=row["sample_flow"]
        for key,color,label in (("valid",BLUE,"Valid"),("no_witness",GRAY,"No witness")):
            value=flow.get(key,0)
            b.barh(i,value,left=base,color=color,height=.62,label=label if i==0 else None)
            base+=value
        residual=sum(flow.values())-base
        b.barh(i,residual,left=base,color=ORANGE,height=.62,label="Other unknown" if i==0 else None)
    b.set(yticks=range(len(chosen)),yticklabels=[DISPLAY[r["method"]]+
          (" · index" if r["scope"]=="selected_index" else " · menu") for r in chosen],
          xlabel="Prespecified selected-route slots",title="(b) Selected-route coverage")
    b.legend(frameon=False,ncol=3,fontsize=8,loc="lower left",bbox_to_anchor=(0,1.09))
    conditions=[r for r in stats["summaries"] if r["scope"]=="fixed" and r["facet"]=="condition"]
    categories=sorted({r["category"] for r in conditions})
    condition_rows={(r["method"],r["category"]):r["confusion"]["joint"] for r in conditions}
    for ax,numerator,denominator,title in (
        (c,"fp","tp","(c) False feasible / predicted feasible"),
        (d,"fn","tn","(d) False infeasible / predicted infeasible"),
    ):
        for i,row in enumerate(fixed):
            for j,(category,color,marker) in enumerate(zip(categories,(BLUE,ORANGE),("o","s"),strict=True)):
                result=condition_rows[row["method"],category]
                bad=result[numerator]
                n=bad+result[denominator]
                y=i+(-.16 if j==0 else .16)
                if n:
                    ax.scatter(100*bad/n,y,color=color,marker=marker,s=16,label=category if i==0 else None)
                    ax.annotate(f"{bad}/{n}",(100*bad/n,y),xytext=(5,0),textcoords="offset points",
                                color=color,va="center",fontsize=7)
                else:
                    ax.text(0,y,"Undefined (0/0)",color=color,va="center",fontsize=7)
        ax.set(yticks=range(len(fixed)),yticklabels=[DISPLAY[r["method"]] for r in fixed],
               ylim=(-.5,len(fixed)-.5),xlim=(-4,65),xlabel="Rate (%)",title=title)
    c.legend(frameon=False,ncol=2,fontsize=8,loc="lower left",bbox_to_anchor=(0,1.09))
    save(out,"F07_feasibility",fig)


def access(out,data,geo):
    fig,axes=plt.subplots(2,2,figsize=(9.7,6.3),layout="constrained")
    issues=sorted({row["issue_s"] for row in data["access"]})
    for i,(ax,(issue,k)) in enumerate(zip(axes.ravel(),[(j,k) for j in issues for k in (1,2)])):
        for j,origin in enumerate(geo["origins"]):
            available=[r for r in data["access"] if r["origin"]==origin and r["issue_s"]==issue and r["status"]=="ok"]
            for status, offset,color,label in ((True,-.12,BLUE,"Recurring"),(False,.12,ORANGE,"Restriction")):
                subset=[r for r in available if (r["arm"]=="R")==status]
                values=[r[f"k{k}_wh"] for r in subset if r[f"k{k}_wh"] is not None]
                value=median(values)*100/26800 if values else 4.8
                ax.scatter(j+offset,value,marker="o" if values else "x",color=color,
                           label=label if j==0 and i==0 else None,s=27)
        ax.set(xticks=range(len(geo["origins"])),xticklabels=[f"O{i+1}" for i in range(len(geo["origins"]))],
               ylabel="Forecast critical SOC (%)",title=f"({chr(97+i)}) Issue {issue} s · k = {k}")
        ax.axhline(5,color=GRAY,ls=":",lw=.75)
    axes[0,0].legend(frameon=False,fontsize=8)
    fig.suptitle("Equal 300-second horizons · crosses indicate no finite threshold",weight="bold")
    save(out,"F08_charging_access",fig)


def runtime(out,data):
    rows=data["ratios"]
    fig,axes=plt.subplots(1,2,figsize=(10,4.5),layout="constrained")
    for ax,family in zip(axes,("synthetic","realistic")):
        this=[r for r in rows if r["family"]==family and r["ratio"] is not None]
        for i,r in enumerate(this):
            value=r["ratio"]
            color=ORANGE if r["endpoint"]=="pipeline" else BLUE
            ax.errorbar(value,i,xerr=[[value-r["lo"]],[r["hi"]-value]],marker="o",ms=4,capsize=2,color=color)
        ax.set(yticks=range(len(this)),yticklabels=[
            f"{r['phase'].replace('_',' ')} · {r['endpoint']} (n={r['pairs']})" for r in this],
            xscale="log",xlabel="FULL-K / DART-EV time ratio",title=f"{family.capitalize()} workloads")
        ax.axvline(1,color=GRAY,lw=.7,ls="--")
        lo,hi=ax.get_xlim()
        ticks=[v for v in (.75,1,1.25,1.5,2,3,4,6) if lo<=v<=hi]
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x,pos:f"{x:g}"))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.invert_yaxis()
    save(out,"F09_update_latency",fig)


def scaling(out,data):
    fig,grid=plt.subplots(2,2,figsize=(9.2,6.7),layout="constrained")
    axes=grid.ravel()
    rows=data["timings"]
    for key,color in (("DART-EV",BLUE),("FULL-K",ORANGE),("FULL-S",GREEN),("REPAIR-S",PURPLE)):
        candidates=[r for r in rows if r["method"]==key]
        bundles=group(candidates,lambda r:(r["case"],r.get("phase")))
        x=[v[0]["states"] for v in bundles.values()]
        axes[0].scatter(x,[median(r["build_ms"] for r in v) for v in bundles.values()],label=key,color=color,s=15,alpha=.75)
        axes[1].scatter(x,[median(r["peak_mib"] for r in v) for v in bundles.values()],label=key,color=color,s=15,alpha=.75)
    for ax,label in zip(axes[:2],("Median build (ms)","Peak working set (MiB)")):
        ax.set(xscale="log",yscale="log",xlabel="Time states",ylabel=label)
    axes[0].legend(frameon=False,fontsize=7)
    direct=[r for r in rows if r.get("forward_ms") is not None]
    if direct:
        sample=min(direct,key=lambda r:(r["states"],r["case"],r["phase"]))
        counts=list(range(1,51))
        setup=sum(sample[k] for k in ("graph_ms","build_ms","forecast_initial_ms"))
        axes[2].plot(counts,[setup+sample["query_ms"]*x for x in counts],label="Indexed",color=BLUE)
        axes[2].plot(counts,[sample["graph_ms"]+sample["forecast_initial_ms"]+sample["forward_ms"]*x for x in counts],
                     label="On-demand",color=ORANGE)
        axes[2].legend(frameon=False,fontsize=7)
        axes[2].set(title=f"(c) {sample['case']} realistic workload",xlabel="Batches of two queries",
                    ylabel="Amortized total (ms)")
    axes[0].set_title("(a) Index build")
    axes[1].set_title("(b) Process peak memory")
    synthetic=group([r for r in rows if r["family"]=="synthetic" and r["method"] in {"DART-EV","FULL-S"}],
                    lambda r:(r["states"],r["sites"],r["k"]))
    for i,((states,sites,k),values) in enumerate(sorted(synthetic.items())):
        for offset,method,color in ((-.12,"DART-EV",BLUE),(.12,"FULL-S",GREEN)):
            memory=median(r["peak_mib"] for r in values if r["method"]==method)
            axes[3].scatter(i+offset,memory,color=color,label=method if i==0 else None,s=26)
    axes[3].set(xticks=range(len(synthetic)),xticklabels=[f"{s/1000:g}k\n{sites} / {k}" for s,sites,k in sorted(synthetic)],
                xlabel="States (top), sites / k (bottom)",ylabel="Peak working set (MiB)",
                yscale="log",title="(d) Synthetic size and site configurations")
    axes[3].legend(frameon=False,fontsize=7)
    save(out,"F10_scalability",fig)


def pipeline(out,data):
    fig,axes=plt.subplots(1,2,figsize=(10,4.2),layout="constrained")
    rows=[r for r in data["timings"] if r["family"]=="realistic" and r["method"] in {"DART-EV","FULL-K"}]
    groups=group(rows,lambda r:(r["phase"],r["method"]))
    names=[f"{s} · {m}" for s,m in sorted(groups)]
    components=(("forecast_ms",BLUE,"Forecast and state expansion"),("patch_ms",GRAY,"Diff"),
                ("mutation_ms",PURPLE,"Graph mutation"),("solver_ms",ORANGE,"Solver"),
                ("query_ms",GREEN,"Query"),("query_serialization_ms",LIGHT,"Serialization"))
    for ax,parts,title in ((axes[0],components,"(a) End-to-end update"),(axes[1],components[1:],"(b) After updated forecast")):
        bases=[0.]*len(names)
        for column,color,label in parts:
            values=[median(r[column] for r in groups[k]) for k in sorted(groups)]
            ax.barh(range(len(names)),values,left=bases,color=color,height=.58,label=label)
            bases=[a+b for a,b in zip(bases,values)]
        ax.set(yticks=range(len(names)),yticklabels=names,xlabel="Median component time (ms)",title=title)
        ax.invert_yaxis()
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,frameon=False,ncol=3,fontsize=8,loc="outside lower center")
    save(out,"F11_pipeline_latency",fig)


def render(out,stats,geo,data,trace):
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"pdf.fonttype":42,
                         "axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":GRAY})
    algorithm(out)
    network(out,geo)
    traffic(out,data,stats["active"])
    grids(out,data)
    energy(out,data,stats["active"])
    vehicle(out,data,trace)
    feasibility(out,stats)
    access(out,data,geo)
    runtime(out,data)
    scaling(out,data)
    pipeline(out,data)
