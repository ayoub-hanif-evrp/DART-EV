"""Render the released figures with the documented presentation corrections."""

from __future__ import annotations

import stage7_figures as rendering

from dart_ev.stage7.common import OUTPUT, read


def criticality(rows):
    fig,(choices,menus,change)=rendering.plt.subplots(1,3,figsize=(13.1,4.7),layout="constrained")
    for arm,color in (("R",rendering.BLUE),("U2",rendering.ORANGE)):
        subset=sorted((row for row in rows if row["Arm"]==arm),key=lambda row:float(row["SOC"]))
        soc=[100*float(row["SOC"]) for row in subset]
        choices.plot(soc,[float(row["Mean known feasible sites"]) for row in subset],
                     marker="o",lw=1.8,label=arm,color=color)
        choices.plot(soc,[float(row["Mean known feasible routes"]) for row in subset],
                     marker="s",lw=1.1,label=arm+" routes",ls=":",color=color)
        menus.plot(soc,[100*float(row["Known reachable share"]) for row in subset],
                   marker="o",label=arm+" reachable",color=color)
        menus.plot(soc,[100*float(row["Known mixed menu share"] or 0) for row in subset],
                   marker="s",ls="--",label=arm+" mixed",color=color)
    choices.set(title="A  Known feasible choices",xlabel="Departure SOC (%)",
                ylabel="Average count per request",ylim=(0,4.1))
    menus.set(title="B  Accessibility near reserve",xlabel="Departure SOC (%)",
              ylabel="Share of menus (%)",ylim=(0,103))
    for axis in (choices,menus):
        rendering.grid(axis)
        axis.legend(fontsize=8,ncol=2)
    paired=rendering.source("matched_energy_and_time")
    for exposure,color,label in (("False",rendering.GRAY,"Unexposed path"),("True",rendering.ORANGE,"Corridor path")):
        subset=[row for row in paired if row["u2_exposed"]==exposure]
        change.scatter([float(row["change_motion_s"]) for row in subset],
                       [float(row["change_peak_wh"]) for row in subset],color=color,label=label,alpha=.5,s=15)
    change.set(title="C  Matched U2 minus R",xlabel="Motion-time change (s)",ylabel="Peak-energy change (Wh)")
    change.axhline(0,color=rendering.GRAY,lw=.8)
    change.axvline(0,color=rendering.GRAY,lw=.8)
    change.legend(fontsize=8)
    rendering.grid(change)
    flips=sum(int(row["R to arm flips"]) for row in rows)
    fig.suptitle(f"Energy feasibility and R/U2 shifts · {flips} route–draw–SOC boundary flips")
    return fig


def two_site(rows):
    baseline=read(OUTPUT/"fitted.json")["baseline"]
    policies=list(dict.fromkeys((baseline,"historical-risk","fixed-risk","history-empirical","proposed","risk-neutral")))
    by_policy={row["Policy"]:row for row in rows if row["Arm"]=="U2"}
    records=[by_policy[policy] for policy in policies]
    fig,(access,overlap)=rendering.plt.subplots(1,2,figsize=(10.5,4.9),layout="constrained")
    ids=rendering.np.arange(len(policies))
    labels=[f"{policy} (locked)" if policy==baseline else policy for policy in policies]
    access.barh(ids-.19,[100*float(row["Selected safe one-site share"]) for row in records],.32,
                color=rendering.BLUE,label="One site")
    access.barh(ids+.19,[100*float(row["Selected safe two-site share"]) for row in records],.32,
                color=rendering.TEAL,label="Both distinct sites")
    access.set(title="A  Known safe access, all requests",xlabel="Share of all requests (%)",xlim=(0,100))
    access.legend(fontsize=8)
    for i,row in enumerate(records):
        if row["Mean weighted Jaccard"]:
            overlap.scatter(100*float(row["Mean weighted Jaccard"]),i,c=rendering.ORANGE,s=38)
    overlap.set(title="B  Overlap of selected pairs",xlabel="Mean shared directed length / union (%)")
    overlap.set_xlim(left=0)
    for axis in (access,overlap):
        axis.set_yticks(ids,labels,fontsize=8.8)
        axis.set_ylim(len(policies)-.5,-.5)
        rendering.grid(axis,"x")
    fig.suptitle(f"Two-site access in held-out U2 · {records[0]['Cases']} requests")
    return fig


def main():
    updated={"fig03_energy_criticality":criticality,"fig09_two_site_access":two_site}
    rendering.FIGURES=[(name,updated.get(name,plot),caption)
                       for name,plot,caption in rendering.FIGURES]
    rendering.build()


if __name__=="__main__":
    main()
