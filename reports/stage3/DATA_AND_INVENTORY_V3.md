# Data and Inventory V3

## Inventory

**Label:** documented partial compatible inventory (`stage3_partial_v1`).

Primary Type2-conservative cohort (3 sites): FastVolt Panoramique, Marina Shopping, Massira Corner. Tafraouti CCS-only excluded for Dacia. Not a census of Casablanca chargers. Coordinate uncertainty 40–150 m (Nominatim/POI). OCM key absent.

## Network

Casablanca-SUMO v2.2 hash unchanged. Passenger legality via `lane.allows("passenger")`. Study extent = SUMO bbox; western malls outside.

## Workbook

SHA-256 `4778abff…`. Seven day sheets store **Travel real-time (min)** and distance for ~440 trajectories × 24 h — not precomputed TTI. Published 73,920 TTI values require free-flow reference; conversion not guessed. Numerical TTI not used in Stage 3 manuscript figures. Stage 1 OD sample remains synthetic Table-0 pairs.
