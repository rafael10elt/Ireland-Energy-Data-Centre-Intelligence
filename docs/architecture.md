# Architecture

## Current state

Source acquisition and provisional standardization exist for five datasets. Initial PostgreSQL DDL, an idempotent loader and a quarterly CSO share view are drafted under `sql/` and `src/`; the DDL has not been applied and the loader has not been run. The roadmap is authoritative for the target design.

## Target flow

Official provider → source adapter → immutable raw artifact plus retrieval metadata/checksum → schema and canonical transformation → quality checks and quarantine → idempotent PostgreSQL load → reconciled analytics views → Power BI.

## Data zones

- `raw`: original source artifacts and retrieval metadata; immutable by batch.
- `staging`: parsed source-shaped records for validation and repeatable transformation.
- `curated`: canonical observations at the source's actual grain.
- `analytics`: documented dimensions, facts and measures for BI.

## Design constraints

- Preserve provider, dataset, licence, attribution, retrieval time and lineage.
- Keep Republic of Ireland and All-Island scopes separate.
- Use timezone-aware timestamps; document UTC/local conversions and daylight-saving effects.
- Include units in measure names and retain source values alongside transformed values where needed.
- Never join low-frequency totals to high-frequency records in a way that repeats totals.
- Align grid and weather data at defensible common grains before comparison.
- Add scheduled automation only after local reruns and recovery are reliable.
