#!/usr/bin/env python3
"""Export verified table data and render the P5 review figures."""

from __future__ import annotations

import argparse
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
from stage5_1_p5_archive import require, sha_file

BLUE, TEAL, ORANGE, GREY, TEXT = "#244D78", "#0D746A", "#B84A20", "#9BA6AC", "#202B39"


def write(path, records):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def json_file(path):
    return json.loads(path.read_bytes())


def make_tables(folder):
    tables = json_file(folder/"verified_tables.json")
    registered = tables["settings"]
    series = [("Primary interaction", registered["primary"]["inference"],"confirmatory"),
              ("Freshness benefit in recurring traffic", tables["freshness_by_arm"]["R"],"prespecified secondary"),
              ("Freshness benefit in disrupted traffic", tables["freshness_by_arm"]["U"],"prespecified secondary"),
              ("One-site sensitivity", registered["single_site"]["inference"],"prespecified secondary"),
              ("Two-site minus one-site interaction", tables["post_confirmatory_exploratory"]["two_site_minus_one_site"],"post-confirmatory exploratory"),
              ("Exposed minus comparison interaction", tables["post_confirmatory_exploratory"]["exposed_minus_comparison"],"post-confirmatory exploratory")]
    write(folder/"contrasts.csv", [{"contrast": label,"classification":kind,"estimate_s":value["mean_s"],"lower_t95_s":value["t95_s"][0],
                                    "upper_t95_s":value["t95_s"][1],"draw_sd_s":value["sd_s"],"independent_draws":value["n"],
                                    "positive_draws":value["positive"]} for label,value,kind in series])
    write(folder/"draw_effects.csv", [{"draw":d,"primary_interaction_s":registered["primary"]["inference"]["draws_s"][d],
                                      "single_site_interaction_s":registered["single_site"]["inference"]["draws_s"][d],
                                      "freshness_R_s":tables["freshness_by_arm"]["R"]["draws_s"][d],
                                      "freshness_U_s":tables["freshness_by_arm"]["U"]["draws_s"][d],
                                      "exposed_interaction_s":tables["by_exposure"]["exposed"]["draws_s"][d],
                                      "comparison_interaction_s":tables["by_exposure"]["unexposed"]["draws_s"][d]} for d in sorted(registered["primary"]["inference"]["draws_s"])])
    write(folder/"method_comparison.csv", [{"environment":name.split(":")[0],"method":name.split(":")[1],**row}
                                            for name,row in tables["baselines"].items()])
    write(folder/"corridor_draws.csv", [{"approach":name,"draw":draw,"experienced_U_minus_R_s":value,
                                       "mean_s":item["inference"]["mean_s"],"draw_sd_s":item["inference"]["sd_s"],
                                       "entry_age_min_s":item["age_range_s"][0],"entry_age_max_s":item["age_range_s"][1]}
                                      for name,item in tables["approaches"].items() for draw,value in sorted(item["inference"]["draws_s"].items())])
    write(folder/"soc_feasibility.csv", [{"geometry":geometry,"soc":soc,"planned_origins":tables["unique_origins"],
                                         "feasible_origins":len(value["feasible_origins"]),"origin_ids":" ".join(value["feasible_origins"]),
                                         "planned_paired_cases":value["planned_paired_cases"],"feasible_paired_cases":value["feasible_paired_cases"]}
                                        for geometry,key in (("connectors",""),("external_only","external_")) for soc in (8,10,15,30)
                                        for value in [registered["primary" if geometry=="connectors" and soc==30 else key+f"soc{soc}"]]])


def make_map(root, folder):
    plan = json_file(root/"results/stage5_1/p4/lock.json")["plan"]
    net = root/plan["network_repository_path"]
    require(sha_file(net) == plan["network_sha256"], "map network differs from the verified study")
    candidate = {edge for route in plan["routes"] for edge in route["edges"]}
    corridor = set(plan["event_edges"])
    paths = {}
    for _, element in ET.iterparse(net,events=("end",)):
        if element.tag == "edge":
            edge = element.get("id")
            if edge in candidate | corridor:
                lane = element.find("lane")
                paths[edge] = [tuple(map(float,p.split(",")[:2])) for p in lane.get("shape").split()]
            element.clear()
    require(paths.keys() == candidate | corridor, "map omitted an audited edge")
    west = min(x for points in paths.values() for x,_ in points)
    south = min(y for points in paths.values() for _,y in points)

    def display(x,y):
        return {"x_km":round((x-west)/1000,5), "y_km":round((y-south)/1000,5)}

    write(folder/"map_edges.csv", [{"edge":edge,"layer":"intervention" if edge in corridor else "candidate","vertex":n,**display(*point)}
                                   for edge,points in sorted(paths.items()) for n,point in enumerate(points)])
    origins = {r["origin"]:r["exposure"] for r in plan["routes"]}
    destinations = {r["edges"][-1]:r["site_id"] for r in plan["routes"]}
    tags = {"fastvolt_afriquia_panoramique":"Afriquia", "fastvolt_marina_shopping":"Marina", "plugshare_massira_corner":"Massira"}
    write(folder/"map_sites.csv", [{"edge":edge,"label":f"O{n}","role":kind,**display(*paths[edge][0])}
                                   for n,(edge,kind) in enumerate(sorted(origins.items()),1)] +
                                  [{"edge":edge,"label":tags[site.split("/")[-1]],"role":"site proxy",**display(*paths[edge][-1])}
                                   for edge,site in sorted(destinations.items())])


def plot_all(folder):
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9.5,"text.color":TEXT,"axes.labelcolor":TEXT,
                         "axes.edgecolor":"#566471","axes.spines.top":False,"axes.spines.right":False,
                         "pdf.fonttype":42,"axes.titleweight":"bold","figure.facecolor":"white","savefig.facecolor":"white"})
    figdir = folder/"figures"
    figdir.mkdir(exist_ok=True)

    def output(fig,name):
        fig.savefig(figdir/(name+".pdf"),bbox_inches="tight",metadata={"CreationDate":None,"ModDate":None})
        fig.savefig(figdir/(name+".png"),bbox_inches="tight",dpi=180)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5,5.4),layout="constrained")
    layers = {}
    for row in read(folder/"map_edges.csv"):
        layers.setdefault((row["edge"],row["layer"]),[]).append((float(row["x_km"]),float(row["y_km"])))
    for layer,color,width in (("candidate",GREY,0.55),("intervention",ORANGE,2.5)):
        ax.add_collection(LineCollection([points for (e,label),points in layers.items() if label==layer],colors=color,linewidths=width,zorder=1 if layer=="candidate" else 2))
    marks = {"site proxy":("^",TEAL,"Charging-site proxy"),"exposed":("D",BLUE,"Exposed origin"),"unexposed":("o",BLUE,"Comparison origin")}
    for row in read(folder/"map_sites.csv"):
        x,y = (float(row[key]) for key in ("x_km","y_km"))
        marker,color,_ = marks[row["role"]]
        ax.scatter(x,y,s=42,c=color,marker=marker,edgecolors="white",linewidths=.7,zorder=5)
        offset = (-5, -9) if row["label"] == "O3" else (5, 5)
        align = "right" if row["label"] == "O3" else "left"
        ax.annotate(row["label"], (x,y), xytext=offset, ha=align, textcoords="offset points",
                    fontsize=8, weight="semibold", zorder=6)
    ax.autoscale()
    ax.margins(.11)
    ax.set_aspect("equal",adjustable="box")
    ax.set(title="Casablanca candidate routes and intervention",xlabel="Local projected east displacement (km)",ylabel="Local projected north displacement (km)")
    ax.legend(handles=[Line2D([0],[0],color=GREY,lw=1,label="Candidate routes"),Line2D([0],[0],color=ORANGE,lw=2.5,label="Restricted corridor")]
              +[Line2D([0],[0],marker=m,ls="none",color=c,label=label) for m,c,label in marks.values()],loc="upper right",frameon=False,fontsize=8)
    output(fig,"01_design_map")

    fig, (a,b) = plt.subplots(2,1,figsize=(7.6,5.3),height_ratios=(1,1.06),layout="constrained")
    draws = read(folder/"draw_effects.csv")
    a.axhline(0,color=GREY,lw=.8)
    a.axhline(30,color=ORANGE,lw=1,ls="--",label="30 s interpretation scale")
    a.plot(range(1,len(draws)+1),[float(r["primary_interaction_s"]) for r in draws],marker="o",ms=4.5,color=BLUE,lw=1)
    a.set(xticks=[1,5,10,15,20],xlabel="Independent evaluation draw",ylabel="Regret interaction (s)",title="A. Primary interaction by draw",ylim=(-1,34))
    a.legend(frameon=False,fontsize=8,loc="upper center")
    entries = read(folder/"contrasts.csv")[:4]
    labels = ["Primary two-site interaction","Freshness benefit · recurring","Freshness benefit · disrupted","One-site interaction"]
    for i,row in enumerate(entries):
        y = 3-i
        x,lo,hi = (float(row[k]) for k in ("estimate_s","lower_t95_s","upper_t95_s"))
        b.errorbar(x,y,xerr=[[x-lo],[hi-x]],fmt="o",ms=5,color=BLUE if i==0 else TEAL,capsize=3)
        b.annotate(f"{x:.2f}",(hi,y),xytext=(5,0),textcoords="offset points",va="center",fontsize=8)
    b.axvline(0,color=GREY,lw=.8)
    b.axvline(30,color=ORANGE,lw=1,ls="--")
    b.set(yticks=[3,2,1,0],yticklabels=labels,xlabel="Mean effect and 95% draw-level t interval (s)",title="B. Interaction and within-environment benefits",xlim=(-8,33))
    b.tick_params(axis="y",length=0)
    output(fig,"02_freshness_effects")

    fig, panels = plt.subplots(1,2,figsize=(7.8,3.7),sharex=True,sharey=True,layout="constrained")
    style = {"H-A":("o",BLUE),"H-T":("s",BLUE),"C-A":("o",ORANGE),"C-T":("s",ORANGE),"F0":("^","#657079")}
    offset = {"R":{"H-A":(4,6),"H-T":(-20,8),"C-A":(7,4),"C-T":(5,-13),"F0":(6,6)},
              "U":{"H-A":(4,6),"H-T":(-25,8),"C-A":(-20,-14),"C-T":(9,-10),"F0":(5,5)}}
    data = read(folder/"method_comparison.csv")
    for ax,arm in zip(panels,("R","U"),strict=True):
        for row in data:
            if row["environment"] != arm:
                continue
            m = row["method"]
            x,y = (float(row[key]) for key in ("route_mae_s","mean_regret_s"))
            marker,color = style[m]
            ax.scatter(x,y,s=46,marker=marker,c=color,zorder=4)
            ax.annotate(m,(x,y),xytext=offset[arm][m],textcoords="offset points",fontsize=8)
        ax.grid(alpha=.18)
        ax.set(title="Recurring" if arm=="R" else "Disrupted",xlabel="Same-route in-motion MAE (s)",xlim=(79,284),ylim=(11,75))
    panels[0].set_ylabel("Mean two-site regret (s)")
    output(fig,"03_prediction_and_regret")

    fig, a = plt.subplots(figsize=(7.4,3.9),layout="constrained")
    rows = read(folder/"corridor_draws.csv")
    series = {key:[row for row in rows if row["approach"]==key] for key in ("short","long")}
    for left,right in zip(series["short"],series["long"],strict=True):
        require(left["draw"]==right["draw"],"approach pairing differs")
        a.plot([0,1],[float(left["experienced_U_minus_R_s"]),float(right["experienced_U_minus_R_s"])],color=GREY,alpha=.28,lw=.7,zorder=1)
    for x,(name,items) in enumerate(series.items()):
        color = TEAL if name=="short" else ORANGE
        a.scatter([x]*len(items),[float(r["experienced_U_minus_R_s"]) for r in items],s=26,color=color,alpha=.8,zorder=3)
        a.scatter(x+.11,float(items[0]["mean_s"]),s=58,marker="D",c=TEXT,zorder=4)
        a.annotate(f"SD {float(items[0]['draw_sd_s']):.1f} s",(x+.11,float(items[0]["mean_s"])),xytext=(7,-2),textcoords="offset points",fontsize=8)
    a.axhline(0,color=GREY,lw=1,ls="--",zorder=0)
    a.set(xticks=[0,1],xticklabels=["Short approach\n143–159 s information age","Long approach\n450–783 s information age"],xlim=(-.22,1.47),
          ylabel="Experienced disrupted minus recurring\ncorridor duration (s)",title="The same mean delay with more variable late exposure")
    a.yaxis.set_major_locator(MultipleLocator(50))
    output(fig,"04_corridor_variability")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prepare", action="store_true",help="also prepare projected map CSVs from the pinned SUMO network")
    args = cli.parse_args()
    root = Path.cwd()
    folder = root/"results/stage5_1/p5"
    make_tables(folder)
    if args.prepare:
        make_map(root,folder)
    plot_all(folder)
