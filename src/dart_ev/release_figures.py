"""Single deterministic PNG renderer for the final DART-EV release."""

import gzip
import json
from statistics import median

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
import numpy as np

from dart_ev.incremental.schema import read
from dart_ev.realism.statistics import percentile
from .release_analysis import PRIOR, SOURCE, csv_read

BLUE="#17658a"
ORANGE="#b65024"
SLATE="#5f6f7c"
INK="#202d37"
PALE="#dde3e8"
TEAL="#327e77"


def style():
    plt.rcParams.update({
        "font.family":"DejaVu Sans","font.size":9,"axes.titlesize":9.5,"axes.labelsize":9,
        "axes.edgecolor":"#a2aeb7","axes.labelcolor":INK,"text.color":INK,
        "xtick.color":INK,"ytick.color":INK,"axes.spines.top":False,"axes.spines.right":False,
        "scatter.marker":"o","legend.fontsize":8.3,"legend.frameon":False,"axes.linewidth":.65,
        "savefig.facecolor":"white","figure.facecolor":"white",
    })


def save(folder,key,fig):
    folder.mkdir(parents=True,exist_ok=True)
    fig.savefig(folder/(key+".png"),dpi=450)
    plt.close(fig)


def panel(ax,label,title):
    ax.set_title(f"{label}  {title}",loc="left",fontweight="semibold",pad=8)


def horizontal_grid(ax):
    ax.set_axisbelow(True)
    ax.grid(True,axis="y",color="#e9edf0",linewidth=.6)


def schematic(folder):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.25),layout="constrained")
    for n,ax in enumerate(axes):
        ax.set(xlim=(-.32,2.39),ylim=(-.73,.81))
        ax.axis("off")
        panel(ax,chr(97+n),"Before revision" if n==0 else "After revision")
        positions=[(0,0),(1,0),(2,.42),(2,-.42)]
        for j,(a,b) in enumerate(((0,1),(1,2),(1,3))):
            x,y=positions[a]
            u,v=positions[b]
            dirty=n==1 and j==2
            ax.annotate("",xy=(u-.13,v),xytext=(x+.13,y),
                        arrowprops={"arrowstyle":"->","color":ORANGE if dirty else SLATE,
                                    "lw":1.5,"linestyle":"--" if dirty else "-"})
            ax.text((x+u)/2,(y+v)/2+(.11 if j<2 else -.20),
                    ("+2","+3","+6" if n else "+4")[j]+" Wh",
                    color=ORANGE if dirty else INK,ha="center",fontsize=8.2)
        for j,(x,y) in enumerate(positions):
            color=ORANGE if n and j<2 else BLUE if j<2 else SLATE
            ax.scatter(x,y,s=245,facecolors="white",edgecolors=color,zorder=4,linewidths=1.15)
            ax.text(x,y,("O","J","A","B")[j],ha="center",va="center",weight="bold",color=color,zorder=5)
        ax.text(0,-.31,"7, 10 Wh" if n else "7, 8 Wh",ha="center")
        ax.text(1,-.37,"5, 8 Wh" if n else "5, 6 Wh",ha="center")
        ax.text(2,.68,"2 Wh",ha="center")
        ax.text(2,-.68,"2 Wh",ha="center")
    save(folder,"F01_method",fig)


def study_area(folder):
    data=read(PRIOR/"network_display.json")
    fig,ax=plt.subplots(figsize=(4.9,5.1),layout="constrained")
    shapes={edge:np.asarray(x) for edge,x in data["shapes"].items()}
    ax.add_collection(LineCollection(list(shapes.values()),colors="#c6d0d8",linewidths=.30,zorder=1))
    x0,y0,x1,y1=data["bounds"]
    ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor="#a4b0bb",
                           linewidth=.7,linestyle=(0,(2,3)),zorder=0))
    for number,item in enumerate(data["corridors"].values()):
        ax.add_collection(LineCollection([shapes[e] for e in item["edges"]],
                                         colors=ORANGE,linewidths=2.2,linestyles="-" if number==0 else "--",zorder=4))
    for i,edge in enumerate(data["origins"],1):
        x,y=shapes[edge][0]
        dx,align=(5,"left") if x<(x0+x1)/2 else (-5,"right")
        dy=4
        if i in (5,8):
            dx,dy,align=(5,-10,"left")
        ax.scatter(x,y,c=BLUE,s=24,edgecolor="white",lw=.5,zorder=5)
        ax.annotate(f"O{i}",(x,y),xytext=(dx,dy),textcoords="offset points",ha=align,fontsize=8,color=BLUE,zorder=7)
    for i,item in enumerate(data["stations"],1):
        x,y=item["xy"]
        ax.scatter(x,y,marker="^",s=43,c=INK,edgecolor="white",lw=.5,zorder=5)
        offsets=(5,4) if i==2 else (5,-7)
        ax.annotate(f"Site {i}",(x,y),xytext=offsets,textcoords="offset points",ha="left",fontsize=8,zorder=7,
                    bbox={"fc":"white","ec":"none","alpha":.85,"pad":.6})
    ax.plot([x0+140,x0+1140],[y0+175,y0+175],color=INK,lw=1.35)
    ax.text(x0+640,y0+240,"1 km",ha="center",fontsize=8)
    ax.annotate("N",xy=(x1-210,y1-125),xytext=(x1-210,y1-620),ha="center",va="top",weight="semibold",
                arrowprops={"arrowstyle":"-|>","lw":.9,"color":INK})
    ax.set(xlim=(x0-95,x1+240),ylim=(y0-90,y1+100),aspect="equal")
    ax.axis("off")
    handles=[Line2D([],[],marker="o",linestyle="none",color=BLUE,label="Origin",ms=5),
             Line2D([],[],marker="^",linestyle="none",color=INK,label="Charging access",ms=6),
             Line2D([],[],color=ORANGE,label="Speed restriction",lw=1.8)]
    fig.legend(handles=handles,loc="outside lower center",ncol=3,handlelength=1.5)
    save(folder,"F02_study_area",fig)


def prediction(folder,prior,fresh):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.65),layout="constrained")
    groups=[
        ([r for r in prior if r["method"]=="old"],"Previous forecast",SLATE,":"),
        ([r for r in prior if r["method"]=="historical_motion"],"Corrected forecast",BLUE,"-"),
        ([r for r in fresh if r["scope"]=="index" and r["status"]=="valid"],"New selected paths",ORANGE,"--"),
    ]
    for i,(ax,key,name,unit) in enumerate(zip(axes,("arrival_s","margin_wh"),("Arrival","Reserve margin"),("s","Wh"))):
        for rows,label,color,pattern in groups:
            values=sorted(abs(r["error_"+key]) for r in rows)
            if values:
                ax.step([0]+values,[0]+[100*(j+1)/len(values) for j in range(len(values))],where="post",
                        color=color,linestyle=pattern,label=label,lw=1.6)
        ax.set(xlabel=f"Absolute error ({unit})",ylim=(0,103),xlim=(0,None))
        ax.set_xscale("symlog",linthresh=10)
        ticks=[v for v in (0,10,30,100,300,1000,3000) if v<=ax.get_xlim()[1]]
        ax.set_xticks(ticks,[str(t) for t in ticks])
        if i==0:
            ax.set_ylabel("Probe share (%)")
        panel(ax,chr(97+i),name)
        horizontal_grid(ax)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="outside lower center",ncol=3)
    save(folder,"F03_prediction_accuracy",fig)


def access(folder,indexes):
    geo=read(PRIOR/"network_display.json")
    names={origin:f"O{i}" for i,origin in enumerate(geo["origins"],1)}
    arms={}
    for row in indexes:
        arms[row["origin"],row["arm"]]=row
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.95),sharey=True,layout="constrained")
    finite = [v/268 for row in arms.values() if row["status"]=="ok" for v in row["answers"]["threshold_wh"]]
    xmin=min(finite or [5.0])-.22
    xmax=max(finite or [6.0])+.40
    for k,ax in enumerate(axes):
        for i,origin in enumerate(names):
            good=[]
            for (p,arm),row in arms.items():
                if p!=origin:
                    continue
                y=i+(-.13 if arm=="R" else .13)
                color=BLUE if arm=="R" else ORANGE
                if row["status"]=="ok" and len(row["answers"]["threshold_wh"])>k:
                    value=row["answers"]["threshold_wh"][k]/268
                    ax.scatter(value,y,color=color,marker="o" if arm=="R" else "D",s=16,zorder=4)
                    good.append((value,y,row["grid_s"]))
                else:
                    ax.text(.99,y,"Limit" if row["status"]!="ok" else "Absent",
                            transform=ax.get_yaxis_transform(),ha="right",va="center",fontsize=7.1,color=color)
            if len(good)==2 and good[0][2]==good[1][2]:
                ax.plot([a[0] for a in good],[a[1] for a in good],color="#a5b1b9",lw=.85,zorder=2)
        ax.set(xlim=(xmin,xmax+.25),yticks=range(len(names)),yticklabels=list(names.values()),
               xlabel="Minimum starting charge (%)",ylim=(len(names)-.5,-.5))
        panel(ax,chr(97+k),("First distinct site","Second distinct site")[k])
        horizontal_grid(ax)
    fig.legend(handles=[Line2D([],[],color=BLUE,marker="o",ls="",label="Recurring"),
                        Line2D([],[],color=ORANGE,marker="D",ls="",label="Speed restriction")],
               loc="outside lower center",ncol=2)
    save(folder,"F04_charging_access",fig)


def speed(folder,ratios):
    fig,ax=plt.subplots(figsize=(6.67,2.75),layout="constrained")
    values=[]
    for row in ratios:
        scope,endpoint=row["scope"],row["endpoint"]
        estimate=row["ratio"]
        if estimate is None:
            continue
        y=(0 if scope=="Local" else 1)+(-.14 if endpoint=="Full pipeline" else .14)
        color=BLUE if endpoint=="Full pipeline" else ORANGE
        ax.errorbar(estimate,y,xerr=[[estimate-row["lo"]],[row["hi"]-estimate]],fmt="o" if color==BLUE else "s",
                    ms=5,color=color,capsize=2.8,lw=1.25)
        values.extend((row["lo"],row["hi"]))
    ax.axvline(1,color=SLATE,lw=.9,ls="--")
    ax.set(xscale="log",yticks=[0,1],yticklabels=["Local changes","Broad changes"],
           ylim=(1.52,-.52),xlabel="Full rebuild time / DART-EV time")
    if values:
        ax.set_xlim(min(.9,min(values)*.92),max(1.60,max(values)*1.10))
        ticks=[q for q in (.5,.75,1,2,5,10,20,50,100,500,1000) if ax.get_xlim()[0]<=q<=ax.get_xlim()[1]]
        ax.set_xticks(ticks,[f"{q:g}" for q in ticks])
    horizontal_grid(ax)
    fig.legend(handles=[Line2D([],[],color=BLUE,marker="o",label="Full pipeline"),
                        Line2D([],[],color=ORANGE,marker="s",label="After patch discovery")],
               loc="outside lower center",ncol=2)
    save(folder,"F05_update_performance",fig)


def scaling(folder,rows):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.70),layout="constrained")
    good=[r for r in rows if r["status"]=="ok"]
    for i,(ax,quantity,title,unit) in enumerate(zip(axes,("elapsed_ms","peak_mib"),("Cold build","Peak memory"),("s","MiB"))):
        for n,step in enumerate((1,2,5)):
            for scope in ("one","eight"):
                selected=[r for r in good if r["step_s"]==step and r["scope"]==scope]
                factor=1000 if i==0 else 1
                color=(BLUE,ORANGE,TEAL)[n]
                fill=(color,"white","#a0c4bf")[n]
                ax.scatter([r["states"]/1000 for r in selected],[r[quantity]/factor for r in selected],
                           facecolors=fill,marker="o" if scope=="one" else "^",
                           edgecolors=color,lw=.8,s=37,zorder=4)
        ax.set(xscale="log",yscale="log",xlabel="Time states (thousands)",ylabel=f"{title} ({unit})")
        ticks=[v for v in (20,50,100,200,500) if ax.get_xlim()[0]<=v<=ax.get_xlim()[1]]
        ax.set_xticks(ticks,[str(v) for v in ticks])
        levels=(.2,.5,1,2,5,10) if i==0 else (100,200,500,1000)
        ax.set_yticks([v for v in levels if ax.get_ylim()[0]<=v<=ax.get_ylim()[1]])
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value,_:f"{value:g}"))
        panel(ax,chr(97+i),title)
        horizontal_grid(ax)
    handles=[Line2D([],[],color=c,markerfacecolor=f,marker="o",ls="",label=f"{j} s grid")
             for j,c,f in zip((1,2,5),(BLUE,ORANGE,TEAL),(BLUE,"white","#a0c4bf"))]
    handles+=[Line2D([],[],color=SLATE,marker=m,ls="",label=p) for m,p in (("o","One origin"),("^","Eight origins"))]
    fig.legend(handles=handles,loc="outside lower center",ncol=5)
    save(folder,"F06_scalability",fig)


def grids(folder,science):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.55),layout="constrained")
    for i,(ax,key,title,ylabel) in enumerate(zip(axes,("padding_s","threshold_difference_wh"),
          ("Clock padding","Threshold displacement"),("Cumulative padding (s)","Difference (Wh)"))):
        for step in (1,2,5):
            values=[r[key] for r in science["grids"] if r["step_s"]==step]
            ax.scatter(np.full(len(values),step),values,color=BLUE,alpha=.34,s=16)
            if values:
                ax.plot(step,median(values),"D",color=ORANGE,ms=5,zorder=5)
        ax.set(xticks=[1,2,5],xlabel="Clock step (s)",ylabel=ylabel,xlim=(.6,5.4))
        ax.axhline(0,color=SLATE,lw=.6)
        panel(ax,chr(97+i),title)
        horizontal_grid(ax)
    save(folder,"S01_discretization",fig)


def energy(folder,prior,fresh):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.8),layout="constrained")
    ground=[r["actual_net_wh"]/float(r["metres"])*1000 for r in prior if r["method"]=="historical_motion"]
    leaf=[float(r["net_wh_per_km"]) for r in csv_read(PRIOR/"measured_ev.csv")]
    data=[ground,leaf]
    for i,(group,c) in enumerate(zip(data,(BLUE,SLATE))):
        axes[0].scatter(group,[i+((j%13)-6)/55 for j in range(len(group))],s=10,c=c,alpha=.35)
        axes[0].errorbar(median(group),i,
                        xerr=[[median(group)-percentile(group,.25)],[percentile(group,.75)-median(group)]],
                        color=c,fmt="D",ms=5,capsize=4,linewidth=1.7)
    axes[0].set(yticks=[0,1],yticklabels=["Casablanca SUMO","Measured Leafs"],
                xlabel="Net electricity (Wh/km)",ylim=(1.45,-.45))
    panel(axes[0],"a","Energy scale")
    samples=json.loads(gzip.decompress((SOURCE/"release_traces.json.gz").read_bytes()))
    representative=next((r for r in fresh if r["scope"]=="index" and r["id"] in samples),None)
    if representative:
        traces=samples[representative["id"]]
        times=np.array([x[0]-traces[0][0] for x in traces])
        ticks=np.array([x[5] for x in traces])
        axes[1].fill_between(times,0,np.maximum(0,ticks),step="post",color=ORANGE,linewidth=0)
        axes[1].fill_between(times,0,np.minimum(0,ticks),step="post",color=BLUE,linewidth=0)
    axes[1].axhline(0,color=SLATE,lw=.7)
    axes[1].set(xlabel="Time since insertion (s)",ylabel="Signed electricity (Wh per s)")
    panel(axes[1],"b","Selected drive")
    horizontal_grid(axes[1])
    save(folder,"S02_energy_and_trace",fig)


def feasibility(folder,prior,fresh):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.8),layout="constrained")
    for i,(ax,name) in enumerate(zip(axes,("Earlier held-out routes","New selected routes"))):
        rows=([r for r in prior if r["method"]=="historical_motion"] if not i else
              [r for r in fresh if r["scope"]=="index" and r["status"]=="valid"])
        lo=min([r[k] for r in rows for k in ("actual_margin_wh","pred_margin_wh")]+[-1.0])
        hi=max([r[k] for r in rows for k in ("actual_margin_wh","pred_margin_wh")]+[1.0])
        limits=(lo-.06*(hi-lo),hi+.06*(hi-lo))
        misses=[r for r in rows if r["pred_reserve"] and not r["actual_reserve"]]
        ax.axvline(0,color="#a4b0ba",lw=.75)
        ax.axhline(0,color="#a4b0ba",lw=.75)
        ax.plot(limits,limits,":",color=SLATE,lw=.75)
        recurring=[r for r in rows if not i or r["arm"]=="R"]
        restricted=[r for r in rows if i and r["arm"]!="R"]
        ax.scatter([r["pred_margin_wh"] for r in recurring],[r["actual_margin_wh"] for r in recurring],
                   c=BLUE,s=13 if not i else 20,alpha=.55)
        ax.scatter([r["pred_margin_wh"] for r in restricted],[r["actual_margin_wh"] for r in restricted],
                   facecolors="none",edgecolors=BLUE,marker="D",s=22,linewidths=.85)
        ax.scatter([r["pred_margin_wh"] for r in misses],[r["actual_margin_wh"] for r in misses],
                   c=ORANGE,marker="x",s=32)
        ax.set(xlim=limits,ylim=limits,xlabel="Forecast reserve margin (Wh)")
        panel(ax,chr(97+i),name)
    axes[0].set_ylabel("Experienced reserve margin (Wh)")
    save(folder,"S03_reserve_decisions",fig)


def decisive(folder,summary):
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.75),layout="constrained")
    part2=summary["part2"]
    rest={c["origins"]:c for c in part2["cumulative"]["restriction"]}
    init={c["origins"]:c for c in part2["cumulative"]["initial"]}
    xs=[1,4,8]
    ax=axes[0]
    for key,label,color,marker in (("index_total_ms","Maintained index",BLUE,"o"),
                                   ("forward_total_ms","Search from every origin",ORANGE,"s"),
                                   ("demand_total_ms","Backward search on demand",TEAL,"^")):
        ax.plot(xs,[rest[x][key] for x in xs],color=color,marker=marker,lw=1.5,label=label)
        ax.plot(xs,[init[x][key] for x in xs],color=color,marker=marker,lw=.8,ls=":",alpha=.65)
    ax.set(xscale="log",yscale="log",xticks=xs,xticklabels=[str(x) for x in xs],
           xlabel="Distinct origins answered",ylabel="Total time (ms)")
    ax.get_xaxis().set_major_formatter(FuncFormatter(lambda v,_:f"{v:g}"))
    panel(ax,"a","Answer every origin (after an update)")
    horizontal_grid(ax)
    ax=axes[1]
    seqs=summary["part1"]["sequences"]
    xs2=[s["per_method"]["full-rebuild"]["total_ms_median"] for s in seqs.values()]
    ys2=[s["per_method"]["index-repair"]["total_ms_median"] for s in seqs.values()]
    ax.scatter(xs2,ys2,color=BLUE,s=30,zorder=4)
    lo=min(min(xs2),min(ys2))*.7; hi=max(max(xs2),max(ys2))*1.4
    ax.plot([lo,hi],[lo,hi],color=SLATE,lw=.9,ls="--")
    ax.set(xscale="log",yscale="log",xlim=(lo,hi),ylim=(lo,hi),
           xlabel="Rebuild everything (ms per sequence)",ylabel="Repair the index (ms per sequence)")
    panel(ax,"b","Update cost in eight sequences")
    horizontal_grid(ax)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="outside lower center",ncol=3)
    save(folder,"F05_update_performance",fig)


def package2_lifecycle(folder,package2):
    """F05: maintained-demand primary comparator + long-revision update ratios."""
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.85),layout="constrained")
    designs=package2["lifecycle_designs"]
    # Main panel uses design-level medians (16 designs); primary = demand-maintained.
    life=designs.get("design_level_ratios_vs_index_topk") or designs["ratios_vs_index_topk"]
    methods=[("demand-maintained","Maintained demand",BLUE,"o"),
             ("demand-driven","Fresh-graph demand",ORANGE,"s"),
             ("forward","Forward search",TEAL,"^"),
             ("index-rebuild","Full rebuild","#7a6f9b","D")]
    ax=axes[0]
    xs=np.arange(len(methods))
    meds=[life[m]["median"] for m,_,_,_ in methods]
    p90s=[life[m]["p90"] for m,_,_,_ in methods]
    ax.axhline(1,color=SLATE,lw=.9,ls="--")
    for i,((method,label,color,marker),med,p90) in enumerate(zip(methods,meds,p90s)):
        size=52 if method=="demand-maintained" else 38
        ax.scatter(i,med,color=color,marker=marker,s=size,zorder=4,label=label)
        ax.vlines(i,min(med,p90),max(med,p90),color=color,lw=1.4)
    ax.set(xticks=xs,xticklabels=[m[1] for m in methods],ylabel="Paired lifecycle ratio",
           ylim=(0.55,max(p90s)*1.12),xlabel="")
    panel(ax,"a","Design-level lifecycle (16 designs)")
    horizontal_grid(ax)
    ax.tick_params(axis="x",labelrotation=18)
    ax=axes[1]
    long=package2["long_revision"]
    order=[("sparse_local_U1","Sparse local"),
           ("larger_exposed_U2","Larger exposed"),
           ("reopen_and_noop","Reopen / no-op"),
           ("mixed_local_broad","Mixed broad")]
    xs2=np.arange(len(order))
    rebuild_u=[long[k]["ratio_rebuild_over_repair_median"] for k,_ in order]
    demand_life=[(long[k].get("lifecycle_ratio_vs_index_topk_median") or {}).get("demand-maintained")
                 for k,_ in order]
    ax.axhline(1,color=SLATE,lw=.9,ls="--")
    for i,(ru,dl) in enumerate(zip(rebuild_u,demand_life)):
        ax.scatter(i-0.12,ru,color=TEAL,marker="^",s=40,zorder=4)
        if dl is not None:
            ax.scatter(i+0.12,dl,color=BLUE,marker="o",s=42,zorder=4)
    ymax=max([v for v in rebuild_u+demand_life if v is not None])*1.12
    ax.set(xticks=xs2,xticklabels=[lab for _,lab in order],
           ylabel="Paired ratio vs repair",
           ylim=(0.7,ymax),xlabel="")
    panel(ax,"b","100-revision matched costs")
    horizontal_grid(ax)
    ax.tick_params(axis="x",labelrotation=18)
    fig.legend(handles=[Line2D([],[],color=c,marker=m,ls="",label=lab)
                        for _,lab,c,m in methods]+[
                        Line2D([],[],color=TEAL,marker="^",ls="",label="Rebuild / repair (update-only)"),
                        Line2D([],[],color=BLUE,marker="o",ls="",
                               label="Maintained demand / repair (full lifecycle)")],
               loc="outside lower center",ncol=3)
    save(folder,"F05_update_performance",fig)


def package2_compression(folder,package2):
    """F06: label compression vs nominal S and origin-scaling lifecycle ratios."""
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.70),layout="constrained")
    by=package2["compression"]["by_S_k2"]
    ax=axes[0]
    Ss=sorted(int(s) for s in by)
    red=[by[str(s)]["label_reduction_median"] for s in Ss]
    sx=[by[str(s)]["S_x_median_of_medians"] for s in Ss]
    ax.plot(Ss,red,color=BLUE,marker="o",lw=1.5,label="Label reduction")
    ax2=ax.twinx()
    ax2.plot(Ss,sx,color=ORANGE,marker="s",lw=1.2,ls="--",label="Effective S_x")
    ax.set(xscale="log",xlabel="Nominal site count S",ylabel="1 − L_topk / L_allsite",
           xticks=Ss,xticklabels=[str(s) for s in Ss],ylim=(-0.05,1.05))
    ax2.set_ylabel("Median reachable sites S_x")
    panel(ax,"a","Compression at k=2")
    horizontal_grid(ax)
    ax=axes[1]
    origin=package2["origin_scaling"]
    keys=sorted(origin,key=lambda k:(int(k.split("_")[0][1:]),int(k.split("_")[1][1:])))
    for key in keys:
        row=origin[key]
        parts=key.split("_")
        origins=int(parts[0][1:])
        budget=int(parts[1][1:])
        ratio=row["ratio_demand_over_index_median"]
        color=BLUE if budget==300 else ORANGE
        ax.scatter(origins,ratio,color=color,marker="o" if budget==300 else "^",s=40,zorder=4)
    ax.axhline(1,color=SLATE,lw=.9,ls="--")
    ax.set(xscale="log",xlabel="Origins",ylabel="Demand / index lifecycle ratio",
           xticks=[1,8,16,32,64],xticklabels=["1","8","16","32","64"])
    panel(ax,"b","Cold origin scaling")
    horizontal_grid(ax)
    fig.legend(handles=[Line2D([],[],color=BLUE,marker="o",ls="",label="300 s / 5 s"),
                        Line2D([],[],color=ORANGE,marker="^",ls="",label="600 s / 5 s"),
                        Line2D([],[],color=BLUE,marker="o",ls="-",label="Label reduction"),
                        Line2D([],[],color=ORANGE,marker="s",ls="--",label="Effective S_x")],
               loc="outside lower center",ncol=4)
    save(folder,"F06_scalability",fig)


def fair_lifecycle(folder,fair):
    """Legacy F05 from Step 7 fair campaign (superseded for equal-service claims)."""
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.75),layout="constrained")
    life=fair["lifecycle_clusters"]["ratios_vs_index_topk"]
    methods=[("demand-driven","On-demand backward",BLUE,"o"),
             ("forward","Forward search",ORANGE,"s"),
             ("index-rebuild","Full rebuild",TEAL,"^")]
    ax=axes[0]
    xs=np.arange(len(methods))
    meds=[life[m]["median"] for m,_,_,_ in methods]
    p90s=[life[m]["p90"] for m,_,_,_ in methods]
    ax.axhline(1,color=SLATE,lw=.9,ls="--")
    for i,((method,label,color,marker),med,p90) in enumerate(zip(methods,meds,p90s)):
        ax.scatter(i,med,color=color,marker=marker,s=40,zorder=4,label=label)
        ax.vlines(i,min(med,p90),max(med,p90),color=color,lw=1.4)
    ax.set(xticks=xs,xticklabels=[m[1] for m in methods],ylabel="Paired lifecycle ratio",
           ylim=(0.8,max(p90s)*1.15),xlabel="")
    panel(ax,"a","Lifecycle totals (24 scenario clusters)")
    horizontal_grid(ax)
    ax.tick_params(axis="x",labelrotation=12)
    ax=axes[1]
    service=fair["lifecycle_clusters"]["service_only_ratios_vs_index_topk"]
    for i,(method,label,color,marker) in enumerate(methods):
        med=service[method]["median"]
        shown=min(med,50)
        ax.scatter(i,shown,color=color,marker=marker,s=40,zorder=4)
        if med>50:
            ax.text(i,48,f"~{med:.0f}×",ha="center",va="top",fontsize=7,color=color)
    ax.axhline(1,color=SLATE,lw=.9,ls="--")
    ax.set(xticks=xs,xticklabels=[m[1] for m in methods],ylabel="Service-only ratio (capped view)",
           ylim=(0,55),xlabel="")
    panel(ax,"b","Query service only (not a lifecycle claim)")
    horizontal_grid(ax)
    ax.tick_params(axis="x",labelrotation=12)
    fig.legend(handles=[Line2D([],[],color=c,marker=m,ls="",label=lab)
                        for _,lab,c,m in methods],
               loc="outside lower center",ncol=3)
    save(folder,"F05_update_performance",fig)


def fair_scaling(folder,fair):
    """Legacy F06 from Step 7 cold-origin scaling."""
    fig,axes=plt.subplots(1,2,figsize=(6.67,2.70),layout="constrained")
    cold=fair.get("cold_scaling") or {}
    ax=axes[0]
    for key,row in sorted(cold.items()):
        parts=key.split("_")
        origins=int(parts[0][1:])
        budget=int(parts[1][1:])
        step=int(parts[2][1:])
        if row.get("build_ms_median") is None:
            continue
        color=BLUE if budget==300 else ORANGE
        marker="o" if step==5 else "s"
        ax.scatter(origins,row["build_ms_median"]/1000,color=color,marker=marker,s=36,zorder=4)
    for cap in fair.get("resource_limit_jobs") or []:
        ax.scatter(cap.get("origins") or 1,30,color=SLATE,marker="x",s=42,zorder=5)
    ax.set(xscale="log",yscale="log",xlabel="Origins",ylabel="Cold build (s)",
           xticks=[1,2,4,8,16,32,64],xticklabels=["1","2","4","8","16","32","64"])
    panel(ax,"a","Cold construction")
    horizontal_grid(ax)
    ax=axes[1]
    for key,row in sorted(cold.items()):
        parts=key.split("_")
        origins=int(parts[0][1:])
        budget=int(parts[1][1:])
        if budget!=300 or "s5" not in key:
            continue
        services=row.get("services") or {}
        dart=(services.get("index-topk") or {}).get("cold_query_total_ms")
        demand=(services.get("demand-driven") or {}).get("cold_query_total_ms")
        if dart is None or demand is None:
            continue
        ax.scatter(origins,demand,color=ORANGE,marker="s",s=30,zorder=3)
        ax.scatter(origins,dart,color=BLUE,marker="o",s=30,zorder=4)
    ax.set(xscale="log",yscale="log",xlabel="Origins",ylabel="Cold query total (ms)",
           xticks=[1,2,4,8,16,32,64],xticklabels=["1","2","4","8","16","32","64"])
    panel(ax,"b","Shared-graph cold queries @ 300 s / 5 s")
    horizontal_grid(ax)
    fig.legend(handles=[Line2D([],[],color=BLUE,marker="o",ls="",label="Maintained index"),
                        Line2D([],[],color=ORANGE,marker="s",ls="",label="On-demand / 600 s build"),
                        Line2D([],[],color=SLATE,marker="x",ls="",label="Resource limit")],
               loc="outside lower center",ncol=3)
    save(folder,"F06_scalability",fig)


def render(folder,science,prior,fresh):
    style()
    main,supp=folder/"main",folder/"supplementary"
    schematic(main)
    study_area(main)
    prediction(main,prior,fresh)
    access(main,science["thresholds"])
    package2=science.get("package2_campaign")
    fair=science.get("fair_campaign")
    if package2 and package2.get("lifecycle_designs"):
        package2_lifecycle(main,package2)
    elif fair and fair.get("lifecycle_clusters"):
        fair_lifecycle(main,fair)
    elif science.get("decisive"):
        decisive(main,science["decisive"])
    else:
        speed(main,science["performance"]["ratios"])
    if package2 and package2.get("compression"):
        package2_compression(main,package2)
    elif fair and fair.get("cold_scaling"):
        fair_scaling(main,fair)
    else:
        scaling(main,science["horizons"])
    grids(supp,science)
    energy(supp,prior,fresh)
    feasibility(supp,prior,fresh)
