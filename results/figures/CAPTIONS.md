# Figure captions

## F01 method

Toy example of exact repair. Travel costs add forward; each node stores the minimum starting charge to reach charging sites A and B (2 Wh reserve). After the arc to B rises from +4 to +6 Wh, only the affected ancestors are updated (Start 7&8→7&10 Wh).

## F02 study area

Casablanca study area from Casablanca-SUMO v2.2 (OpenStreetMap-derived). Blue markers are trip starts; triangles are street approaches to three listed charging locations (not operating chargers). Orange/gold lines are temporary speed limits U1 and U2.

## F03 compression

Keeping only the two cheapest distinct charging sites removes up to 78.8% of stored labels at 100 sites (panel a). Panel b compares all-site storage with top-2 storage; at 100 sites the medians are 1,139,494 versus 241,993 labels. This is label storage, not total computer memory.

## F04 repeated revisions

One hundred matched traffic updates with the same queries after every update. Panel a shows total seconds for search without an index, full rebuild, and DART-EV. Numbers mark how many times slower search is than DART-EV. Panel b shows the three repeats (diamonds = medians). Overall search/DART-EV median 9.03×.

## F05 short lifecycle

Sixteen short scenarios. Points are scenario designs; large markers are medians. Values above 1 mean the other method is slower than DART-EV. Against search on an already-updated graph the median is 0.955 (6/16 favour DART-EV) — no clear short-panel win.

## F06 physical validation

Simulator checks only. Panel a: median arrival-time error for first/second site options (23 s / 63 s on the matched same-charge panel). Panel b: predicted versus actual spare battery; the shaded corner is wrongly predicted as feasible. Near-empty cases still produce wrong yes decisions.

## S01 discretization

Effect of time-step rounding on charge thresholds, and peak memory for eight trip starts. Crosses mark builds that hit the memory limit.

## S02 charging access

Change in required starting charge after a speed restriction (restricted minus baseline). Points on zero are unchanged.

## S03 validation diagnostics

Reserve yes/no decisions for first site, second site and near-empty stress, plus arrival-time error for old, corrected and new forecast cohorts.
