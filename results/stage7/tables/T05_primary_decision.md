# U2 energy-safe access decisions

Primary near-reserve SOC band: 8, 10, 12%. Loss and regret in seconds. Positive baseline-minus-proposed differences favor proposed. Confidence intervals are paired across independent draws, and bounds account for unknown selected outcomes. Chosen-known reserve percentage excludes abstentions and uncertain cases.

| Policy | Role | requests | known_loss | loss_lower_s | loss_upper_s | safe_pct | safe_upper_pct | violation_all_pct | violation_all_upper_pct | violation_chosen_known_pct | chosen_reserve_known | abstain_pct | censored | unknown | safe_time_s | regret_lower_s | regret_upper_s | oracle_coverage_pct | oracle_reachable_pct | Primary draws | Mean effect (s) | Lower t95 (s) | Upper t95 (s) | Missing bound low (s) | Missing bound high (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CT-distance | validation-locked baseline | 360 | 360 | 880.025 | 880.025 | 67.222 | 67.222 | 10.556 | 10.556 | 13.571 | 280 | 22.222 | 0 | 0 | 431.442 | 21.525 | 44.558 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| FF-distance | secondary | 360 | 360 | 918.386 | 918.386 | 65.556 | 65.556 | 12.222 | 12.222 | 15.714 | 280 | 22.222 | 0 | 0 | 455.165 | 59.886 | 82.919 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| HT-distance | secondary | 360 | 360 | 858.5 | 858.5 | 68.333 | 68.333 | 9.444 | 9.444 | 12.143 | 280 | 22.222 | 0 | 0 | 422.195 | 0 | 23.033 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| entry-distance | secondary | 360 | 360 | 858.5 | 858.5 | 68.333 | 68.333 | 9.444 | 9.444 | 12.143 | 280 | 22.222 | 0 | 0 | 422.195 | 0 | 23.033 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| entry-duration-risk | secondary | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| entry-history-energy | secondary | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| entry-point | secondary | 360 | 360 | 894.35 | 894.35 | 65.278 | 65.278 | 2.222 | 2.222 | 3.292 | 243 | 32.5 | 0 | 0 | 412.621 | 35.85 | 58.883 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| fixed-risk | secondary | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| historical-risk | secondary | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| history-empirical | secondary | 360 | 360 | 1101.111 | 1101.111 | 50 | 50 | 0 | 0 | 0 | 180 | 50 | 0 | 0 | 402.222 | 242.611 | 265.644 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| proposed | primary proposed | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| proposed-risk-0.05 | secondary | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| proposed-risk-0.2 | secondary | 360 | 360 | 1101.111 | 1101.111 | 50 | 50 | 0 | 0 | 0 | 180 | 50 | 0 | 0 | 402.222 | 242.611 | 265.644 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| risk-neutral | secondary | 360 | 360 | 858.5 | 858.5 | 68.333 | 68.333 | 31.667 | 31.667 | 31.667 | 360 | 0 | 0 | 0 | 422.195 | 0 | 23.033 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| shuffled-pairs | secondary | 360 | 360 | 1187.339 | 1187.339 | 44.444 | 44.444 | 0 | 0 | 0 | 160 | 55.556 | 0 | 0 | 421.512 | 328.839 | 351.872 | 98.333 | 68.333 | NA | NA | NA | NA | NA | NA |
| CT-distance minus proposed | confirmatory primary | 360 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | 20 | -307.314 | -349.961 | -264.667 | -307.314 | -307.314 |
