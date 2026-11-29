"""Check both disruptions on separate engineering-seed controls."""

from __future__ import annotations

from dart_ev.stage7.campaign import run_home
from dart_ev.stage7.common import OUTPUT, read, require, save
from dart_ev.stage7.energy import xml
from dart_ev.stage7.observations import output_file


def totals(dataset, corridor, slot):
    return sum(dataset[e][slot] for e in corridor)


def physical_windows(directory, manifest, edges, left, right):
    frame = [e.attrib for period in xml(output_file(directory, manifest,"edge.xml.gz"))
             if left <= float(period.get("begin")) < float(period.get("end")) <= right
             for e in period.findall("edge") if e.get("id") in edges]
    return {feature:sum(float(row.get(feature,"0")) for row in frame)
            for feature in ("waitingTime","timeLoss","entered","left","sampledSeconds")}


def main():
    geometry = read(OUTPUT/"geometry-panel-v1.json")
    engineering = read(OUTPUT/"engineering.json")
    data = []
    for draw in engineering["draws"]:
        for arm in ("U1","U2"):
            span = geometry["corridors"][arm]["edges"]
            event = geometry["events"][arm][0]
            results = []
            for env in ("R",arm):
                stopped = run_home(geometry,draw,env,"stopped")
                features = read(stopped/"forecast-view.json")["view"]["current"]
                volume = totals(features,span,0)
                n = totals(features,span,2)
                require(volume > 0 and n > 0,"insufficient engineering corridor evidence")
                directory=run_home(geometry,draw,env,"full")
                manifest=read(directory/"manifest.json")
                if env==arm:
                    recorded = manifest["physical"]["settings"]
                    require(set(recorded) == {str(event[k]) for k in ("on","off")},"missing intervention recovery")
                    for lane in event["lanes"]:
                        require(recorded[str(event["on"])][lane][1]==recorded[str(event["off"])][lane][1],
                                "lane permissions changed")
                results.append({"mean_speed_mps":totals(features,span,1)/volume,"complete_link_clocks":n,
                                "mean_link_transit_s":totals(features,span,3)/n,"observed_vehicle_s":volume,
                                "active":physical_windows(directory,manifest,span,1140,1440),
                                "post_restore":physical_windows(directory,manifest,span,event["off"],event["off"]+300)})
            a,b=results
            reduction=1-b["mean_speed_mps"]/a["mean_speed_mps"]
            correct=reduction>=.2 and b["mean_link_transit_s"]>a["mean_link_transit_s"]
            data.append({"draw":draw["draw"],"archetype":draw["archetype"],"arm":arm,"R":a,"U":b,
                         "speed_reduction":reduction,"meets_screen":correct})
    qualified={arm:sum(d["arm"]==arm and d["meets_screen"] for d in data) for arm in ("U1","U2")}
    verdict="PASS" if min(qualified.values())>=1 else "NO_QUALIFYING_CONTROL"
    save(OUTPUT/"manipulation.json",{"status":verdict,"rows":data,"qualified":qualified})
    require(verdict=="PASS","fresh engineering manipulation gate failed")
    print("Fresh control manipulation",qualified,flush=True)


if __name__=="__main__":
    main()
