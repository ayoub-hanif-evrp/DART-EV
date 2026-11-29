# Beyond Travel-Time Prediction Accuracy: The Decision Value of Traffic Information for Redundant EV Charging Access

## Abstract

Traffic information guides route choices before the conditions those routes will encounter are known. We measured how the decision value of current versus historical information changes between recurring rush-hour traffic and a temporary corridor restriction. In matched SUMO simulations on a Casablanca road network, four information strategies selected two routes to distinct electric vehicle charging-site proxies. We evaluated their experienced minimax regret against the best feasible pair in the same candidate set. Across 20 independent synthetic demand and behavior draws, the historical-minus-current regret benefit was $+11.15$ s greater under disruption (95% draw-level confidence interval $[7.75, 14.55]$ s). All 20 draw interactions were positive, and the full interval lay below the prespecified 30 s practical interpretation scale. Both current strategies had higher whole-route mean absolute error than their historical counterparts, and the historical traversal strategy remained competitive. The results quantify a modest improvement in bounded two-site decisions under one simulated disruption.

**Keywords** Dynamic traffic assignment, traveler information, route choice, decision regret, electric vehicle charging access, traffic microsimulation

## Introduction

Travelers make route choices before reaching downstream queues, where the traffic state may differ from the one observed at departure. Better forecasts in seconds can improve a decision if they correctly distinguish the alternatives relevant to that choice. For a battery electric vehicle (EV) seeking two distinct charging options, the comparison also depends on which sites are reachable with the remaining charge and on which route determines the slower member of a pair.

Early traveler-information studies assessed the value of real-time guidance under recurring and nonrecurring congestion (Levinson 2003). Prediction studies used contemporaneous and historical records to improve route travel-time estimates (Chien and Kuchipudi 2003). Time-dependent shortest paths account for when vehicles enter links (Chabini 1998). The closest traffic-routing studies model recurrent and nonrecurrent conditions and use new information to adapt the route (Güner et al. 2012; Levering et al. 2022). Decision-focused prediction formalizes the loss incurred by acting on a forecast (Elmachtoub and Grigas 2022). In EV routing, shortest feasible paths with charging stops (Baum et al. 2019), energy-feasible dynamic assignment (Graf et al. 2022), and adaptive routing using charger occupancy (Dastpak et al. 2024) address different decisions. Accessibility studies assess geographic provision and other dimensions of access, including user perceptions (Zhang and Cao 2025) and spatiotemporal demand and travel conditions (Li et al. 2026).

We ask how much more the current information strategies reduce regret during disruption than during recurring congestion, using the same frozen departure decision in both environments. We cross information source with measurement primitive and score all four strategies on the same route-specific microscopic outcomes. The comparison connects experienced downstream traffic, prediction error and a bounded two-site decision on routes that satisfy a modeled energy reserve.

## Matched microsimulation design

We used SUMO 1.28.0 (Lopez et al. 2018) with the Casablanca-SUMO v2.2 network and synthetic morning rush-hour demand archetype (Attioui 2026). The road geometry is derived from OpenStreetMap. Five fixed origins, three compatible charging-site proxies from a partial curated inventory, and 28 directed candidate routes were selected before confirmatory outcomes (Figure [1](#fig-network)). Routes terminate at street endpoints near the inventory locations. We use $R$ for recurring rush-hour traffic and $U$ for the same demand with a temporary speed restriction on a 781.27 m corridor. In $U$, 27 lanes on nine external links were set to 9.723 m/s from simulation time 1020 to 3900 s, keeping vehicle permissions fixed.

<a name="fig-network"></a>

![Figure 1](../../results/stage5_1/p5/figures/01_design_map.png)

**Figure 1.** Union of 28 frozen routes from five origins to three street-level charging-site proxies. Diamonds mark the two origins in the prespecified exposure group. Local projected coordinates are in kilometres. Network source is Casablanca-SUMO v2.2 (Attioui 2026). Road geometry © OpenStreetMap contributors.

Four separate recurring training draws supplied historical observations. The first developmental pilot failed the late-window manipulation check in a two-window design. The early decision window was then fixed and its manipulation validated prospectively with fresh pilot draws before evaluation. The locked evaluation used 20 independent pairs of demand and SUMO behavior seeds. Within each draw, both arms used the same generated demand and behavior seed. Departure times were jittered by at most 45 s from the same 6,000-vehicle origin?destination and route pattern.

For each draw and arm, a stopped no-probe run supplied current observations through 1440 s, and a continuing no-probe run supplied the comparison state at the 1500 s request and the recovery observations. Each candidate route was simulated separately by replaying from zero and injecting one probe at the request time. The 1,120 probes had matching observed predecision states and event histories relative to their own continuing controls. Traffic could evolve differently after insertion, including between alternatives in the same arm. The 80 no-probe controls supported the physical audits. The inherited manipulation criteria were met in 19 of 20 draws, with all 20 retained. All probe outcomes were valid and uncensored.

## Forecasts, decisions and inference

### Causal route scores and feasible choices

For each external link $e$ with length $\ell_e$ and nominal speed $v^0_e$, methods use either recurring historical records ($H$) or the causally available record from the matched arm and draw ($C$). Both use the 300 s window ending at $t_c=1440$ s, 60 s before the request. The aggregate-speed primitive ($A$) weights mean bin speeds $v_b$ by sampled vehicle-seconds $w_b$. With $B_e$ the eligible full 60 s bins, its cost is $$\tau^A_e=\frac{\ell_e}{\max(0.5,\;\sum_{b\in B_e} w_b v_b/\sum_{b\in B_e}w_b)} .$$ The completed-traversal primitive ($T$) uses $\tau^T_e=|J_e|^{-1}\sum_{j\in J_e} t_{ej}$, where $J_e$ contains verified full external-link traversals ending in $(1140,1440]$ and $t_{ej}$ is an elapsed traversal duration. A source edge-window contributes to $A$ with at least 30 sampled vehicle-seconds and to $T$ with at least three verified traversals. The historical estimators pool the eligible observations over four training draws. The current estimators use one stopped record. Any unsupported link uses the common nominal free-flow cost $\ell_e/v^0_e$. The same free-flow baseline (F0) uses this cost on every link. With $\kappa_p$ the static free-flow allowance for the internal connectors on route $p$, each strategy $m$ issues a departure snapshot score $$\widehat T_m(p)=\sum_{e\in p}\tau_{em}+\kappa_p ,$$ where the sum is over external links. Experienced motion clocks include actual time on internal connectors. Scores use a common allowance for these movements and are held fixed at departure.

Let $\mathcal P_o$ be the frozen route menu for origin $o$, $s(p)$ the site served by $p$, and $x$ the departure state of charge (SOC) as a fraction. The energy surrogate is $\alpha D(p)$, with $\alpha=0.117249$ kWh/km and $D$ the total distance in km including the internal connectors. With usable capacity $B=26.8$ kWh and reserve $r=0.05$, the choice sets are $$\begin{align}
 \mathcal P_o(x)&=\{p\in\mathcal P_o: x-\alpha D(p)/B \ge r\}, \notag\\
 \mathcal A_k(o,x)&=\{a\subseteq\mathcal P_o(x): |a|=|\{s(p):p\in a\}|=k\}.
 \label{eq:sets}
\end{align}$$ The primary decision uses $x=0.30$ and $k=2$. A method chooses $a_m\in\arg\min_{a\in\mathcal A_k}\max_{p\in a}\widehat T_m(p)$, with ties resolved by the sorted site and path identifiers.

### Experienced loss and draw-level contrasts

Let $T^{\rm req}_{de}(p)$ be the elapsed time from the 1500 s request to physical arrival in draw $d$ and environment $e\in\{R,U\}$. With horizon $h=1800$ s, the restricted experienced set loss and regret are $$\begin{align}
 L_{de}(a)&=\max_{p\in a}\min\{T^{\rm req}_{de}(p),h\}, \notag\\
 g_{deo,m}&=L_{de}(a_m)-\min_{a\in\mathcal A_k(o,x)}L_{de}(a).
 \label{eq:loss}
\end{align}$$ The hindsight reference can compare only the same feasible choices. The maximum uses two separate realized route counterfactuals and measures the slower alternative in the pair. It gives no probability of backup-route or charger reliability. Forecast mean absolute error (MAE) is calculated for the same routes against in-motion time, while regret uses the request clock.

We take the historical-minus-current regret difference within each primitive, average the two primitives, then subtract the recurring value from the disrupted value. Averaging the five fixed origins equally gives the draw-level interaction $$\begin{align}
 b_{deo} &= \tfrac12\sum_{q\in\{A,T\}} (g_{deo,Hq}-g_{deo,Cq}), \notag\\
 \Delta_d &= \frac{1}{5}\sum_{o=1}^{5}(b_{dUo}-b_{dRo}),\qquad
 \bar{\Delta} = \frac{1}{20}\sum_{d=1}^{20}\Delta_d.
 \label{eq:interaction}
\end{align}$$ A positive value indicates a larger benefit under disruption. The same oracle term cancels in each within-primitive difference of regrets, leaving $L_{de}(a_{Hq})-L_{de}(a_{Cq})$. Recomputing $\Delta_d$ from these selected losses gives the same interaction for every draw. We use a two-sided 95% Student $t$ interval, $\bar\Delta\pm t_{0.975,19}s_\Delta/\sqrt{20}$, and a sensitivity interval from 10,000 paired draw bootstrap resamples. Within each resample we retain repeated draws with their multiplicities. Origins, routes and methods within a draw are correlated. Intervals for other contrasts are descriptive and unadjusted for multiple comparisons.

## Results

### A positive, modest two-site interaction

All 100 paired origin?draw cases had complete outcome and oracle coverage. The primary mean interaction was $+11.15$ s with a 95% draw-level interval of $[7.75, 14.55]$ s and a paired bootstrap interval of $[8.14, 14.34]$ s. All 20 independent draw estimates were positive (Figure [2](#fig-interaction)). The upper interval endpoint was below the prespecified 30 s practical interpretation scale. The underlying benefit averaged 7.65 s in recurring traffic and 18.80 s under disruption (Table [1](#tab-effects)). The prespecified primitive-specific interactions were $+17.49$ s for aggregate speed and $+4.81$ s for completed traversals.

<a name="tab-effects"></a>

**Table 1.** Primary interaction and prespecified condition and one-site results. Each contrast uses 20 independent paired synthetic draws with equal weighting of the five origins. Intervals are two-sided 95% Student $t$ intervals, in seconds. Positive benefits favor the current-information strategy.

| Contrast | Mean (s) | 95% CI (s) |
|---|---:|---:|
| Two-site interaction (primary) | $+11.15$ | $[7.75, 14.55]$ |
| Recurring benefit | $+7.65$ | $[2.72, 12.58]$ |
| Disrupted benefit | $+18.80$ | $[13.27, 24.33]$ |
| One-site interaction | $-0.18$ | $[-3.78, 3.42]$ |

<a name="fig-interaction"></a>

![Figure 2](../../results/stage5_1/p5/figures/02_freshness_effects.png)

**Figure 2.** Two-site decision regret interaction in the 20 paired draws (A), and mean effects with 95% draw-level t intervals (B). Each draw contributes five origin pairs. The 30 s line marks the registered practical scale. Draw order identifies simulations and carries no temporal interpretation.

### Whole-route error and decision regret

Both current primitives had higher whole-route MAE than their corresponding historical primitives in both arms (Figure [3](#fig-performance)). The historical traversal strategy H-T remained competitive. The mean advantage of C-A over H-T, expressed as H-T minus C-A regret, was $-15.27$ s (95% CI $[-25.51, -5.03]$ s) in recurring traffic and $+0.32$ s ($[-10.81, 11.45]$ s) under disruption. The disrupted direction remains unresolved. C-T had the lowest observed mean regret under disruption at 23.69 s. The improvement of C-A over H-A compares two aggregate-speed strategies and depends on that choice of baseline.

<a name="fig-performance"></a>

![Figure 3](../../results/stage5_1/p5/figures/03_prediction_and_regret.png)

**Figure 3.** Whole-route in-motion MAE and mean two-site regret by method and environment. Each MAE averages errors within origin–draw cases across 560 valid routes per environment. Regret uses 100 complete decisions per environment. Lower values represent better performance on each axis.

### Corridor timing, choice size and modeled feasibility

From the physical entry and exit clocks, the two registered approaches each had a mean experienced corridor penalty of 41.75 s (disrupted minus recurring). Across the 20 draws, the standard deviation was 16.97 s on the short approach and 61.59 s on the long approach, a ratio of 3.63. Entry followed the observation cutoff by 143--159 s and 450--783 s, respectively. The experienced delay was positive in 20 short-approach and 14 long-approach draws. On the long approach, 6 draw means were negative despite both routes having positive C-A corridor forecasts. These are approach-specific diagnostics from two routes per approach per draw. Route geometry and traffic trajectories also differ between the approaches.

The one-site interaction was close to zero (Table [1](#tab-effects)). In two additional post-confirmatory contrasts, the two-site interaction exceeded the one-site interaction by $+11.33$ s (95% CI $[6.16, 16.50]$ s, positive in 19 of 20 draws), and the exposed-minus-comparison origin contrast was $+16.50$ s (95% CI $[8.55, 24.45]$ s). The largest origin contribution accounted for 63.4% of the net equal-weight interaction sum. The origin groups contain two and three fixed origins, and changing the choice size changes the loss being measured. These contrasts describe heterogeneity within the panel.

At 8% departure SOC, the connector-inclusive geometry retained two-site feasibility at 1 of five origins (20 of 100 paired cases). With external-link distance alone, 3 of five origins were feasible (60 of 100 cases). All five were feasible under both distance conventions at 15% and 30%. The modeled reserve and path geometry constrain the options available to EVs with low SOC. The primary comparison uses a charge level at which two sites are reachable from all five origins under the surrogate.

## Discussion and conclusion

In this panel the benefit of the current-information strategies for a two-site choice was larger during disruption. The increase was modest against the registered interpretation scale. Forecast accuracy and decision quality rewarded different aspects of the scores. The first metric measures time error across the full route menu. The second depends on which routes the scores select and on their experienced times relative to a feasible hindsight reference. The performance of H-T is therefore important when assessing the value of current information, as is the distinction between the two measurement primitives.

The strategy contrast combines observation age and contemporaneous traffic state with differences in pooling, empirical support and fallback usage. For example, in recurring traffic the fallback length shares were 46% for C-A and 36% for H-T. The design supports inference about the strategies as implemented. The separate exposure result shows why the traffic actually encountered at corridor entry matters, while the approach comparison leaves age, geometry and traffic history jointly varying. The uncertainty reflects demand and simulator behavior within one synthetic rush-hour archetype, one intervention and request time, and the five fixed origins and three sites. Post-insertion traffic changes are part of the simulated route-specific outcomes. The study evaluates individual departure decisions and leaves the effects of widespread deployment on network assignment open.

The study shows how to separate changes in forecast accuracy from changes in experienced regret under a fixed departure decision. Its charging-access interpretation applies to the tested street endpoints and the distance-based energy surrogate. Battery consumption, charger availability and charging queues would require separate evidence.

### Reproducibility

The [checksum-indexed evidence](https://github.com/ayoub-hanif-evrp/DART-EV/tree/184dd1e350c696ae04fd0a9ab5c9481f436a7af4/results/stage5_1/p5) provides tables, figure data and audit records. The supplement documents the public witnesses and full archive.

## References

Attioui, Mehdi. 2026. *A Synthetic One-Year, 5-Minute Resolution Traffic--Air Quality--Meteorology Time Series Generated from SUMO Microsimulations on the Real OpenStreetMap Network*. Casablanca-SUMO v2.2, Zenodo dataset. <https://doi.org/10.5281/zenodo.21794792>.

Baum, Moritz, Julian Dibbelt, Andreas Gemsa, Dorothea Wagner, and Tobias Zündorf. 2019. "Shortest Feasible Paths with Charging Stops for Battery Electric Vehicles." *Transportation Science* 53 (6): 1627--55. <https://doi.org/10.1287/trsc.2018.0889>.

Chabini, Ismail. 1998. "Discrete Dynamic Shortest Path Problems in Transportation Applications: Complexity and Algorithms with Optimal Run Time." *Transportation Research Record: Journal of the Transportation Research Board* 1645 (1): 170--75. <https://doi.org/10.3141/1645-21>.

Chien, Steven I-Jy, and Chandra Mouly Kuchipudi. 2003. "Dynamic Travel Time Prediction with Real-Time and Historic Data." *Journal of Transportation Engineering* 129 (6): 608--16. <https://doi.org/10.1061/(ASCE)0733-947X(2003)129:6(608)>.

Dastpak, Mohsen, Fausto Errico, Ola Jabali, and Federico Malucelli. 2024. "Dynamic Routing for the Electric Vehicle Shortest Path Problem with Charging Station Occupancy Information." *Transportation Research Part C: Emerging Technologies* 158: 104411. <https://doi.org/10.1016/j.trc.2023.104411>.

Elmachtoub, Adam N., and Paul Grigas. 2022. "Smart "Predict, Then Optimize"." *Management Science* 68 (1): 9--26. <https://doi.org/10.1287/mnsc.2020.3922>.

Graf, Lukas, Tobias Harks, and Prashant Palkar. 2022. "Dynamic Traffic Assignment for Electric Vehicles." *22nd Symposium on Algorithmic Approaches for Transportation Modelling, Optimization, and Systems (ATMOS 2022)*, Open access series in informatics, vol. 106: 6:1--15. <https://doi.org/10.4230/OASIcs.ATMOS.2022.6>.

Güner, Ali R., Alper Murat, and Ratna Babu Chinnam. 2012. "Dynamic Routing Under Recurrent and Non-Recurrent Congestion Using Real-Time ITS Information." *Computers & Operations Research* 39 (2): 358--73. <https://doi.org/10.1016/j.cor.2011.04.012>.

Levering, Nikki, Marko Boon, Michel Mandjes, and Rudesindo Núñez-Queija. 2022. "A Framework for Efficient Dynamic Routing Under Stochastically Varying Conditions." *Transportation Research Part B: Methodological* 160: 97--124. <https://doi.org/10.1016/j.trb.2022.04.001>.

Levinson, David. 2003. "The Value of Advanced Traveler Information Systems for Route Choice." *Transportation Research Part C: Emerging Technologies* 11 (1): 75--87. <https://doi.org/10.1016/S0968-090X(02)00023-2>.

Li, Wan, Ruixiao Sun, Meiyu (Melrose) Pan, Chieh (Ross) Wang, and Pingen Chen. 2026. "Charging Accessibility and Its Implications for Optimal Infrastructure Distribution." *Journal of Transport Geography* 137: 104817. <https://doi.org/10.1016/j.jtrangeo.2026.104817>.

Lopez, Pablo Alvarez, Michael Behrisch, Laura Bieker-Walz, et al. 2018. "Microscopic Traffic Simulation Using SUMO." *2018 21st International Conference on Intelligent Transportation Systems (ITSC)*, 2575--82. <https://doi.org/10.1109/ITSC.2018.8569938>.

Zhang, Yuerong, and Yanghui Cao. 2025. "Towards a Combined Framework for Public Electric Vehicle Charger Accessibility in London." *Journal of Transport Geography* 129: 104438. <https://doi.org/10.1016/j.jtrangeo.2025.104438>.
::::::::::::::::
