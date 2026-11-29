"""Render the Stage 7 PNG figures and vector companions from CSV evidence."""

from __future__ import annotations

import csv
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

from dart_ev.stage7.common import OUTPUT, ROOT, sha

OUT = OUTPUT / "figures"
DATA = OUTPUT / "figure_data"
BLUE = "#1E5A83"
TEAL = "#137F72"
ORANGE = "#BA4B23"
PURPLE = "#7D5196"
INK = "#172836"
GRAY = "#7B8992"
LIGHT = "#DDE6EA"

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10.5,"axes.labelcolor":INK,"text.color":INK,
                     "axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":GRAY,"axes.titleweight":"bold",
                     "axes.titlepad":10,"axes.grid":False,"legend.frameon":False,"pdf.fonttype":42,
                     "savefig.facecolor":"white"})


def source(stem):
    with (DATA/f"{stem}.csv").open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))


def grid(ax, axis="y"):
    ax.grid(axis=axis,color=LIGHT,lw=.75)
    ax.set_axisbelow(True)


def output(fig, stem):
    OUT.mkdir(parents=True,exist_ok=True)
    fig.savefig(OUT/f"{stem}.png",dpi=320,bbox_inches="tight",pad_inches=.09)
    fig.savefig(OUT/f"{stem}.pdf",bbox_inches="tight",pad_inches=.09,
                metadata={"CreationDate":None,"ModDate":None})
    plt.close(fig)


def design(data):
    fig,ax=plt.subplots(figsize=(8.8,7.5),layout="constrained")
    x0,y0=min(float(r["x_m"]) for r in data),min(float(r["y_m"]) for r in data)
    groups=defaultdict(list)
    for r in data:
        groups[r["kind"],r["id"]].append((((float(r["x_m"])-x0)/1000,(float(r["y_m"])-y0)/1000),r["label"]))
    for layer,color,width in (("candidate","#95A7B2",.75),("U1",ORANGE,2.8),("U2",PURPLE,2.8)):
        paths=[[xy for xy,_ in rows] for (kind,_),rows in groups.items() if kind==layer]
        ax.add_collection(LineCollection(paths,colors=color,linewidths=width,zorder=2 if layer!="candidate" else 1))
    for (role,ident),points in groups.items():
        if role not in ("site","seen origin","held-out origin"):
            continue
        xy,label=points[0]
        marker,color={"site":("^",TEAL),"seen origin":("o",BLUE),"held-out origin":("D",ORANGE)}[role]
        ax.scatter(*xy,s=54,marker=marker,c=color,edgecolors="white",linewidths=.7,zorder=4)
        offset=(7,-10) if ident.startswith("-") else (7,5)
        ax.annotate(label,xy,xytext=offset,textcoords="offset points",fontsize=9,color=INK,weight="semibold")
    ax.autoscale()
    ax.margins(.1,.13)
    ax.set_aspect("equal",adjustable="box")
    ax.set(title="Casablanca route panel and disruption corridors",xlabel="Local projected easting (km)",
           ylabel="Local projected northing (km)")
    marks=[Line2D([],[],color=c,lw=w,label=lab) for c,w,lab in (
        ("#95A7B2",1,"Candidate menu"),(ORANGE,3,"U1 all-lane slowdown"),(PURPLE,3,"U2 one-lane slowdown"))]
    marks += [Line2D([],[],color=c,marker=m,ls="none",label=lab) for m,c,lab in (
             ("o",BLUE,"Development origin"),("D",ORANGE,"Held-out origin"),("^",TEAL,"Type 2 proxy"))]
    ax.legend(handles=marks,loc="upper center",bbox_to_anchor=(.5,-.10),ncol=2,fontsize=9)
    fig.supxlabel("24 directed routes · 6 origins · 3 site proxies · Source geometry © OpenStreetMap contributors",fontsize=9)
    return fig


def energy_truth(data):
    fig,(a,b)=plt.subplots(2,1,figsize=(8.6,6.1),layout="constrained")
    toy=[row for row in data if row["case"]=="toy-reference"]
    t0=float(toy[0]["time_s"])
    x=[float(r["time_s"])-t0 for r in toy]
    net=[float(r["net_wh"]) for r in toy]
    for label,vals,color,style in (("Gross consumed",[float(r["gross_wh"]) for r in toy],BLUE,"-"),
                                   ("Regenerated",[float(r["regen_wh"]) for r in toy],TEAL,"-"),
                                   ("Net",net,ORANGE,"-"),("Peak to date",np.maximum.accumulate(net),PURPLE,"--")):
        a.plot(x,vals,label=label,color=color,ls=style,lw=2)
    a.set(title="A  SUMO battery counters in the deterministic fixture",xlabel="Time since physical departure (s)",ylabel="Energy (Wh)")
    a.legend(ncol=2,fontsize=9)
    for kind,lab,color in (("U2-safe","Direct safe start",TEAL),("U2-unsafe","Direct unsafe start",ORANGE)):
        rows=[r for r in data if r["case"]==kind]
        t0=float(rows[0]["time_s"])
        b.plot([float(r["time_s"])-t0 for r in rows],[float(r["capacity_wh"]) for r in rows],label=lab,color=color,lw=1.9)
    b.axhline(float(data[0]["reserve_wh"]),ls="--",color=GRAY,lw=1.2,label="5% reserve")
    b.set(title="B  Same U2 engineering path, two departure charges",xlabel="Time since physical departure (s)",ylabel="Available battery energy (Wh)")
    b.legend(ncol=3,fontsize=9)
    for ax in (a,b):
        grid(ax)
    return fig


def criticality(data):
    fig,(a,b,c)=plt.subplots(1,3,figsize=(13.1,4.7),layout="constrained")
    for arm,c in (("R",BLUE),("U2",ORANGE)):
        rows=sorted((r for r in data if r["Arm"]==arm),key=lambda r:float(r["SOC"]))
        x=[100*float(r["SOC"]) for r in rows]
        a.plot(x,[float(r["Mean known feasible sites"]) for r in rows],marker="o",lw=1.8,label=arm,color=c)
        a.plot(x,[float(r["Mean known feasible routes"]) for r in rows],marker="s",lw=1.1,label=arm+" routes",ls=":",color=c)
        b.plot(x,[100*float(r["Known reachable share"]) for r in rows],marker="o",label=arm+" reachable",color=c)
        b.plot(x,[100*float(r["Known mixed menu share"] or 0) for r in rows],marker="s",ls="--",label=arm+" mixed",color=c)
    a.set(title="A  Known feasible choices",xlabel="Departure SOC (%)",ylabel="Average count per request",ylim=(0,4.1))
    b.set(title="B  Accessibility near reserve",xlabel="Departure SOC (%)",ylabel="Share of menus (%)",ylim=(0,103))
    for ax in (a,b):
        grid(ax)
        ax.legend(fontsize=8,ncol=2)
    flip=sum(int(r["R to arm flips"]) for r in data)
    fig.suptitle(f"Energy feasibility and R/U2 shifts · {flip} route–draw–SOC boundary flips")
    pairs=source("matched_energy_and_time")
    for exposed, color, label in (("False",GRAY,"Unexposed path"),("True",ORANGE,"Corridor path")):
        sub=[r for r in pairs if r["u2_exposed"]==exposed]
        c.scatter([float(r["change_motion_s"]) for r in sub],[float(r["change_peak_wh"]) for r in sub],
                  color=color,label=label,alpha=.5,s=15)
    c.set(title="C  Matched U2 minus R",xlabel="Motion-time change (s)",ylabel="Peak-energy change (Wh)")
    c.axhline(0,color=GRAY,lw=.8)
    c.axvline(0,color=GRAY,lw=.8)
    c.legend(fontsize=8)
    grid(c)
    return fig


def quality(data):
    fig,axes=plt.subplots(2,2,figsize=(11.2,6.8),layout="constrained")
    for i,(kind,unit) in enumerate((("time","s"),("energy","Wh"))):
        methods=list(dict.fromkeys(r["method"] for r in data if r["kind"]==kind))
        ids=np.arange(len(methods))
        for arm,color,offset in (("R",BLUE,-.17),("U2",ORANGE,.17)):
            errors=[[float(r["error"]) for r in data if r["method"]==method and r["arm"]==arm] for method in methods]
            axes[i,0].bar(ids+offset,[np.mean(np.abs(row)) for row in errors],.32,color=color,label=arm)
            axes[i,1].bar(ids+offset,[np.mean(row) for row in errors],.32,color=color,label=arm)
        for j,(ax,stat) in enumerate(zip(axes[i],("Mean absolute error","Signed bias"),strict=True)):
            ax.set(title=f"{'ABCD'[i*2+j]}  {kind.title()} {stat.lower()}",ylabel=f"{stat} ({unit})")
            ax.set_xticks(ids,methods,rotation=24,ha="right")
            ax.axhline(0,color=GRAY,lw=.8)
            ax.legend(fontsize=8)
            grid(ax)
    return fig


def primary(data):
    draws=[row for row in data if row["type"]=="draw"]
    policies=sorted((r for r in data if r["type"]=="policy" and r["Role"]!="confirmatory primary"),
                    key=lambda r:float(r["loss_lower_s"]))
    point=next(r for r in data if r["Role"]=="confirmatory primary")
    fig,(a,b,c)=plt.subplots(1,3,figsize=(15.2,6.1),gridspec_kw={"width_ratios":[1,1.2,.85]},layout="constrained")
    y=np.arange(len(draws))
    for j,draw in enumerate(draws):
        a.plot([float(draw["lo"]),float(draw["hi"])],[j,j],color=GRAY,lw=1.2)
        a.scatter(float(draw["effect"]) if draw["effect"] else .5*(float(draw["lo"])+float(draw["hi"])),j,s=17,c=BLUE)
    if point["Mean effect (s)"]:
        mu,lo,hi=(float(point[k]) for k in ("Mean effect (s)","Lower t95 (s)","Upper t95 (s)"))
        a.errorbar(mu,len(y)+1,xerr=[[mu-lo],[hi-mu]],color=ORANGE,fmt="D",capsize=5,lw=2)
    a.axvline(0,c=GRAY,lw=1)
    a.set_yticks([*y,len(y)+1],[*(r["draw"].replace("test-","") for r in draws),"Mean"])
    a.set(title="A  Locked comparator minus proposed",xlabel="Paired loss difference (s)",ylabel="Independent U2 draw")
    grid(a,"x")
    labels=[r["Policy"] for r in policies]
    for n,r in enumerate(policies):
        color=ORANGE if r["Role"]=="primary proposed" else TEAL if r["Role"]=="validation-locked baseline" else GRAY
        b.barh(n,float(r["loss_lower_s"]),color=color,alpha=.8,height=.62)
        b.scatter(float(r["regret_lower_s"]),n,c=INK,marker="|",s=100)
    b.set_yticks(np.arange(len(labels)),labels,fontsize=8.5)
    b.invert_yaxis()
    b.set(title="B  Absolute U2 loss and regret",xlabel="All-request mean (s)")
    b.legend(handles=[Line2D([],[],marker="|",ls="none",color=INK,label="Regret"),
                      Line2D([],[],marker="s",ls="none",color=TEAL,label="Locked baseline"),
                      Line2D([],[],marker="s",ls="none",color=ORANGE,label="Proposed")],fontsize=8)
    grid(b,"x")
    ecdf=source("locked_decision_ecdf")
    for role,label,color in (("validation-locked baseline","Locked baseline",TEAL),("primary proposed","Proposed",ORANGE)):
        name=next(r["Policy"] for r in policies if r["Role"]==role)
        values=np.sort([float(r["loss_upper_s"]) for r in ecdf if r["policy"]==name])
        c.step(values,100*np.arange(1,len(values)+1)/len(values),where="post",label=label,color=color,lw=2)
    c.set(title="C  All-request loss distribution",xlabel="Upper observed loss (s)",ylabel="Cumulative share (%)",
          xlim=(0,1850),ylim=(0,103))
    c.legend(loc="lower right",fontsize=8)
    grid(c)
    fig.suptitle(f"Energy-safe access in held-out U2 · {len(draws)} independent draws · {float(point['requests']):g} requests")
    return fig


def safety(data):
    fig,axes=plt.subplots(1,3,figsize=(12.2,4.4),layout="constrained")
    for lab,color in (("proposed-risk-0.05",PURPLE),("proposed",TEAL),("proposed-risk-0.2",ORANGE),("risk-neutral",BLUE)):
        rows=sorted((r for r in data if r["arm"]=="U2" and r["policy"]==lab),key=lambda r:float(r["soc"]))
        captions={"proposed-risk-0.05":"5% guard","proposed":"10% guard","proposed-risk-0.2":"20% guard","risk-neutral":"No guard"}
        for ax,field in zip(axes,("safe_pct","violation_all_pct","abstain_pct"),strict=True):
            ax.plot([100*float(r["soc"]) for r in rows],[float(r[field]) for r in rows],label=captions[lab],color=color,marker="o",ms=3.7)
    for ax,title in zip(axes,("A  Verified safe arrival","B  Observed reserve violation","C  Abstention"),strict=True):
        ax.set(title=title,xlabel="Departure SOC (%)",ylabel="Share of all requests (%)",ylim=(0,103))
        grid(ax)
    axes[0].legend(loc="lower right",fontsize=8)
    fig.suptitle("Held-out U2 safety trade-offs")
    return fig


def interval_points(ax,rows,key,lok,hik,label,title):
    for i,row in enumerate(rows):
        if row.get(key):
            value,lo,hi=(float(row[k]) for k in (key,lok,hik))
            ax.errorbar(value,i,xerr=[[value-lo],[hi-value]],color=BLUE,fmt="o",capsize=3,lw=1.3)
    ax.axvline(0,color=GRAY,lw=.8)
    ax.set_yticks(np.arange(len(rows)),[r[label] for r in rows],fontsize=8.6)
    ax.invert_yaxis()
    ax.set(title=title,xlabel="Baseline or comparator minus proposed (s)")
    grid(ax,"x")


def mechanisms(data):
    fig,(a,b)=plt.subplots(1,2,figsize=(12.2,5.0),layout="constrained")
    interval_points(a,data,"Comparator minus proposed (s)","Lower t95 (s)","Upper t95 (s)","Comparator","A  Prespecified ablations")
    raw=source("fig07_joint_residuals")
    for arm,color in (("R",BLUE),("U2",ORANGE)):
        pts=[r for r in raw if r["arm"]==arm]
        b.scatter([float(r["time_error_s"]) for r in pts],[float(r["energy_error_wh"]) for r in pts],
                  c=color,s=13,alpha=.42,label=arm+" (route records)")
    b.set(title="B  Paired estimated-minus-actual residuals",xlabel="Motion-time error (s)",ylabel="Peak-energy error (Wh)")
    b.axhline(0,color=GRAY,lw=.8)
    b.axvline(0,color=GRAY,lw=.8)
    b.legend(fontsize=8)
    return fig


def robustness(data):
    fig,(a,b)=plt.subplots(1,2,figsize=(12,6.2),layout="constrained")
    main=[r for r in data if not r["Scope"].startswith(("Origin ","Omit "))]
    origin=[r for r in data if r["Scope"].startswith("Origin ")]
    interval_points(a,main,"Mean benefit (s)","Lower t95 (s)","Upper t95 (s)","Scope","A  Arm, demand and SOC strata")
    interval_points(b,origin,"Mean benefit (s)","Lower t95 (s)","Upper t95 (s)","Scope","B  Fixed origins in U2")
    return fig


def two_site(data):
    eligible=("HT-distance","historical-risk","fixed-risk","history-empirical","proposed","risk-neutral")
    records=[row for row in data if row["Arm"]=="U2" and row["Policy"] in eligible]
    fig,(a,b)=plt.subplots(1,2,figsize=(10.5,4.9),layout="constrained")
    ids=np.arange(len(records))
    a.barh(ids-.19,[100*float(r["Selected safe one-site share"]) for r in records],.32,color=BLUE,label="One site")
    a.barh(ids+.19,[100*float(r["Selected safe two-site share"]) for r in records],.32,color=TEAL,label="Both distinct sites")
    a.set(title="A  Known safe access, all requests",xlabel="Share of all requests (%)")
    a.legend(fontsize=8)
    for i,row in enumerate(records):
        if row["Mean weighted Jaccard"]:
            b.scatter(100*float(row["Mean weighted Jaccard"]),i,c=ORANGE,s=38)
    b.set(title="B  Overlap of selected pairs",xlabel="Mean shared directed length / union (%)")
    for ax in (a,b):
        ax.set_yticks(ids,[r["Policy"] for r in records],fontsize=8.8)
        ax.invert_yaxis()
        grid(ax,"x")
    return fig


FIGURES = [
    ("fig01_design_map",design,"Frozen candidate links, independent spatial holdout origins, site proxies and both engineering interventions. Projected offsets in km."),
    ("fig02_energy_truth",energy_truth,"Deterministically named toy and U2 witnesses. Curves use battery output ticks; arrival-only energy is reconciled separately with tripinfo."),
    ("fig03_energy_criticality",criticality,"Known feasibility versus modeled departure SOC. Same-route paired change counts include all valid classifications."),
    ("fig04_forecast_quality",quality,"Held-out valid route predictions by arm and estimator. Bars show route-record MAE and signed bias."),
    ("fig05_primary_decision",primary,"U2 paired all-request loss contrasts by independent draw, the mean t interval and absolute policies. Orange marks proposed and teal the validation-selected baseline."),
    ("fig06_safety_tradeoff",safety,"Nominal risk operating points on the same held-out SOC grid. All panels use planned-request denominators."),
    ("fig07_mechanism_ablation",mechanisms,"Descriptive paired method ablations and held-out route time–energy residual dependence."),
    ("fig08_robustness",robustness,"Descriptive paired uncertainty across fixed origin groups, demand archetypes, SOC, arms and interaction."),
    ("fig09_two_site_access",two_site,"Same-draw secondary two-site outcomes and route overlap. Site operation and joint reliability remain outside the estimand."),
]


def build():
    index = ["# Stage 7 figure index","","Each available figure was rendered at 320 DPI with a vector PDF companion. Profiles and counts retain their source denominators.","",
             "| Figure | Technical caption | PNG | Vector | Source CSV |","|---|---|---|---|---|"]
    files = {}
    supplemental={"fig03_energy_criticality":"matched_energy_and_time",
                  "fig05_primary_decision":"locked_decision_ecdf","fig07_mechanism_ablation":"fig07_joint_residuals"}
    built=0
    for stem,plot,caption in FIGURES:
        table=DATA/f"{stem}.csv"
        if not table.is_file():
            index.append(f"| {stem} | Evaluation evidence unavailable for this plot. | — | — | — |")
            continue
        output(plot(source(stem)),stem)
        extra=supplemental.get(stem)
        link=f" · [Supplemental CSV](../../results/stage7/figure_data/{extra}.csv)" if extra else ""
        index.append(f"| {stem} | {caption} | [PNG](../../results/stage7/figures/{stem}.png) | [PDF](../../results/stage7/figures/{stem}.pdf) | [CSV](../../results/stage7/figure_data/{stem}.csv){link} |")
        data_files=(table,DATA/f"{extra}.csv") if extra else (table,)
        for path in (*data_files,OUT/f"{stem}.png",OUT/f"{stem}.pdf"):
            files[path.relative_to(ROOT).as_posix()]=sha(path)
        built+=1
    (ROOT/"reports/stage7/FIGURE_INDEX.md").write_text("\n".join(index)+"\n",encoding="utf-8",newline="\n")
    from dart_ev.stage7.common import save
    save(OUT/"figure_hashes.json",files)
    print(f"Rendered {built} figures with source CSV, PNG and PDF.",flush=True)


if __name__=="__main__":
    build()
