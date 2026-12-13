"""Distinct-terminal compression for bound rows (STEP 14R-C2) — **opt-in**.

Independently truncating lower and upper rows to top-k sites does **not**
preserve arbitrary per-site certificates. Default solvers retain all-site rows.

When compression is enabled for *ranked threshold* reporting only:
- Ranked L/U values may use order statistics of retained sites.
- Sites absent from a truncated row are **not** certified unreachable.
- Witness reconstruction still requires feasible upper labels for claimed sites.
- Frontier dependency tracking uses all-site (or over-approx) information.

See ``proofs/bound_compression.md``.
"""

from __future__ import annotations

from dart_ev.incremental.energy import INF


def top_k_sites_by_need(per_site: dict, k: int) -> dict:
    """Retain the k finite lowest-need sites (ties by site id)."""
    ranked = sorted(
        ((need, site) for site, need in per_site.items() if need is not INF),
        key=lambda t: (t[0], t[1]),
    )[:k]
    return {site: need for need, site in ranked}


def ranked_from_compressed(per_site_compressed: dict, k: int, *, all_site_count=None):
    """Order statistics from a compressed map.

    If ``all_site_count`` is known and compressed has fewer finite sites than
    needed ranks, missing ranks are INF — never invent finite thresholds.
    """
    finite = sorted(v for v in per_site_compressed.values() if v is not INF)
    out = []
    for j in range(1, k + 1):
        out.append(finite[j - 1] if j <= len(finite) else INF)
    return out


COMPRESSION_DEFAULT = False
COMPRESSION_CLAIMS = {
    "ranked_thresholds": "optional under all-site reference agreement tests",
    "site_identity": "NOT preserved by independent L/U truncation",
    "witnesses": "require feasible upper labels; compression must not drop them",
    "unreachability": "missing from truncated row ≠ unreachable",
}
