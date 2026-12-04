# Figure captions

## F01 method

A hypothetical road update changes the energy cost to site B. The terminal thresholds for sites A and B stay at the 2 Wh reserve. The two ancestor states recompute their distinct-site labels.

## F02 study area

Casablanca study footprint in the pinned metric SUMO grid. The dashed boundary contains the legal passenger graph used for expansion. Markers show eight origins and three compatible street-access proxies. Orange marks the two speed-restriction corridors. Geometry source is Casablanca-SUMO v2.2 based on OpenStreetMap.

## F03 prediction accuracy

Empirical error distributions for the earlier and corrected forecasts on the same 144 legal paths across 12 independent draws. The dashed line shows a separate sample of 16 new index-selected drives forecast at their actual search grid. The horizontal scale is linear up to 10 and logarithmic beyond.

## F04 charging access

Starting battery needed to reach the first and second distinct sites within 600 s. Compare recurring and restricted arms for the eight assigned origin–draw combinations. Lines join matched grids. Origins whose 2 s expansion exceeded its cap use the documented 5 s fallback.

## F05 update performance

Sealed fair campaign (Step 7; ratio = baseline / DART-EV). Left: paired end-to-end lifecycle ratios on 24 scenario clusters versus on-demand backward, forward search and full rebuild (median with p90 whisker; dashed parity). Right: service-only ratios on the same clusters (display capped; annotations show large query-only factors that must not be mixed with lifecycle totals). Historical unequal-service headlines are not plotted.

## F06 scalability

Sealed fair-campaign cold builds versus origin count (left; × marks expected resource limits). Right: shared-graph cold query totals at 300 s / 5 s for the maintained index versus on-demand backward. Longer-horizon caps remain distinct from inaccessible sites.

## S01 discretization

Clock padding and minimum-charge difference for 12 fixed development routes. Each dot is a route and each diamond is a median. The comparison propagates the forecast along the same path on a continuous clock.

## S02 energy and trace

Measured net-electricity scale from 59 held-out VED traces from two Leafs and 144 earlier Casablanca SUMO probes. Diamonds indicate medians with interquartile spans. The right panel shows the first evaluable fresh selected route. Positive ticks consume and negative ticks regenerate electricity.

## S03 reserve decisions

Forecast and experienced minimum reserves relative to the 5% boundary. The panels show the earlier 144 fixed routes and the 16 fresh selected routes. Hollow diamonds identify the fresh restriction arm. Crosses identify the two earlier reserve misses from one paired draw.
