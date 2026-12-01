# Casablanca-SUMO inputs

The application uses the v2.2 original road network and the normal and rush-hour route archetypes by Mehdi Attioui. The supplied dataset license is CC BY 4.0. The geometry derivative records the source path and hash of the input-only legacy footprint, lookup origins, access proxies and fixed scenario intervention. The archive preserves the original footprint and past experiments. The evaluation uses fresh seeded controls and probes. [Casablanca-SUMO v2.2](https://doi.org/10.5281/zenodo.21794792)

Run python scripts/fetch_casablanca.py to populate the three runtime files and the original attribution, or place the original unmodified ZIP under datasets/casablanca_sumo/raw before running the command. Both the source archive and extracted network and demands are SHA-256 pinned. Existing mismatched files are left for inspection. The configuration uses only the original version 2.2 network plus the two identified demand files, without republishing the source archive.

Charging listings remain directory-attributed. The three Type 2-compatible matched points are road access proxies. The remaining primary listing has no confirmed Type 2 compatibility for this representative analysis. The earlier snapping errors and coordinate uncertainties are preserved in geometry.json and the source inventory. No operational availability or charging session data were collected.

There is no repository-wide software license grant in the source history or in this package. The source dataset's license covers that dataset and its derivatives under its terms. Choose a software license only with the rights holder's authorization.
