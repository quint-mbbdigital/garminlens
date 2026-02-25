# DATA_FLOW.md

## End-to-End Data Flow

```mermaid
flowchart TD
    A[Import: ZIP / FIT / Watched / Email] 
    --> B[Ingestion Pipeline\n(INGESTION.md)]
    
    B --> C[Raw Vault\nFIT blob + parsed JSON]
    B --> D[Canonical DuckDB\n(activities, lengths_*, hr_samples)]
    
    D --> E[Quality & Normalization\n(QUALITY_AND_NORMALIZATION.md)]
    
    E --> F[Metric Engine\n(config/metrics/swim.yaml)\nPace, SWOLF, DPS, HR drift…]
    F --> G[Reconstruction Engine\n(heuristics/set_reconstruction.yaml)\nSets, labels, flow metrics]
    
    G --> H[Computed Cache\nmaterialized views + computed_metrics table]
    
    H --> I[Analytics & Coaching\n(trends, experiments, levers)]
    I --> J[Local FastAPI + CLI]
    J --> K[Frontend Dashboards\n(3-lens home, timeline, frontier, drawer)]
```

**Every arrow is deterministic and config-driven.**

## Detailed Step Sequence (with triggers)

1. **Import** → Ingestion (see INGESTION.md)
2. **Parse & Store Raw** → `raw_vault` + `activities` insert
3. **Normalize** → unit conversion, pool inference, timezone fix
4. **Compute Metrics** → Polars transforms from `config/metrics/*.yaml` (length → set → session rollups)
5. **Reconstruct Sets** → gap/pace/stroke heuristics from `config/heuristics/set_reconstruction.yaml`
6. **Cache & Materialize** → update `computed_metrics`, `sets_swim`, DuckDB views
7. **Quality Gate** → run all checks; flag issues in `activities.metadata`
8. **Analytics Refresh** → rolling windows, PRs, experiment scoring
9. **UI Update** → frontend polls `/activities` or uses local Zustand cache

## Data Provenance Flow

Every computed value carries a `provenance` JSON column:
```json
{
  "source_fields": ["time_seconds", "stroke_count"],
  "transforms": ["normalize_to_meters", "swolf_formula_v1"],
  "config_version": "1.0",
  "computed_at": "2026-02-20T18:30:00Z"
}
```

Used for tooltips and “Explain this number”.

## Re-computation Triggers

- Re-ingest same activity → full refresh of that activity only
- Config change (metrics or heuristics) → optional global re-compute (CLI flag)

## Performance Targets (from TECHNICAL_STANDARDS.md)

- Single 200-length swim: < 2 s end-to-end
- 2 years of data dashboard load: < 300 ms

## Related Documents

- `docs/INGESTION.md`
- `docs/DATA_MODEL.md`
- `docs/METRICS.md`
- `docs/RECONSTRUCTION.md`
- `docs/ARCHITECTURE.md` (high-level diagram)

Last updated: 2026-02-20  
Version: 1.0
