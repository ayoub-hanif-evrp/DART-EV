"""Network inventory, site-identity grouping, and multi-network smoke helpers (STEP 13)."""

from .site_identity import (
    ConnectorRecord,
    SiteGroup,
    group_connectors,
    inventory_from_primary_csv,
    summarize_groups,
)
from .synthetic_external import (
    NETWORK_ID as SYNTHETIC_EXTERNAL_ID,
    build_synthetic_external_graph,
    load_synthetic_external_descriptor,
)
from .validate import run_network_oracle_smoke

__all__ = [
    "ConnectorRecord",
    "SiteGroup",
    "SYNTHETIC_EXTERNAL_ID",
    "build_synthetic_external_graph",
    "group_connectors",
    "inventory_from_primary_csv",
    "load_synthetic_external_descriptor",
    "run_network_oracle_smoke",
    "summarize_groups",
]
