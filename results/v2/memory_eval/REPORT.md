# Isolated memory evaluation (STEP 12)

**Representation change:** Inverse.compile lru_cache interning (maxsize=65536)
**Language ablation:** None — pure Python; no Rust/C++/Numba in this step

## Methodology

One fresh Python process per method; peak RSS via GetProcessMemoryInfo on Windows when available; tracemalloc peak secondary; label_count distinct from RAM

## Findings

- Inverse intern cache recorded 28 hits across isolated runs (representation sharing; not an algorithmic complexity change).
- Inactive-state GC not implemented: requires a live-reference proof (prefer correctness over aggressive collection).

## Peak RSS delta vs graph-only (bytes)

```json
{
  "graph-only": 0,
  "index-topk": 135168,
  "index-allsite": 135168,
  "demand-driven": 131072,
  "forward": 151552,
  "cert-baseline": 1105920,
  "selective-demand": 471040
}
```

## Tracemalloc peak delta vs graph-only (bytes)

```json
{
  "graph-only": 0,
  "index-topk": 2072,
  "index-allsite": 2232,
  "demand-driven": 63787,
  "forward": 63787,
  "cert-baseline": 906197,
  "selective-demand": 345689
}
```

## Component profile (in-process, not RSS)

```json
{
  "graph_build_ms": 0.6561,
  "inverse_recompile_all_ms": 0.0244,
  "inverse_cache_after_recompile": {
    "hits": 17,
    "misses": 11,
    "maxsize": 65536,
    "currsize": 11
  },
  "index_topk_build_ms": 0.1016,
  "demand_query_ms": 0.0827,
  "forward_query_ms": 0.1881
}
```

