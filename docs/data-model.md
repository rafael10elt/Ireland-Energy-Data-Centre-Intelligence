# PostgreSQL data model

## Status

Initial PostgreSQL DDL has been drafted under `sql/ddl/`, and an idempotent CSV loader is implemented under `src/energy_intel/load/`. The DDL has not been applied and the loader has not been run against a database; processed files are local and ignored by Git.

## Schemas

- `raw`: source registry, execution log, file manifest, rejected records and quality results. Raw source files remain immutable files on disk and are referenced by manifests/checksums.
- `staging`: run-scoped JSON records retaining source rows before curated upserts.
- `curated`: source-grain records for CSO, SEAI, EirGrid and Met Éireann.
- `analytics`: validated derived views and, later, BI dimensions/facts.

## Curated grains and keys

| Table | Grain | Primary key | Unit / handling |
| --- | --- | --- | --- |
| `curated.cso_mec02_observation` | Quarter × CSO consumption group | period code, group code | `value_gwh`; national Republic series. |
| `curated.seai_sei01_observation` | Energy flow × year × fuel type | flow code, year, fuel code | `value_ktoe`; preserve published sign and category codes. |
| `curated.eirgrid_system_observation` | Source DateTime serial × GMT offset | serial, offset | Metrics remain in JSON until units, types and timezone semantics are confirmed. Geography prefixes remain in metric names. |
| `curated.weather_daily_observation` | Source station × date | source ID, date | Station metadata is explicit; field values and quality indicators remain separate JSON objects. |

The EirGrid workbook has both `IE`, `NI` and `AI` metric series. Do not mix those scopes. Its DateTime serial and GMT offset are both part of the key; no timezone conversion is assumed. The Met Éireann records are station observations, not national aggregates.

## Analytics view

`sql/analytics/001_cso_data_centre_share.sql` calculates quarterly data-centre share only by joining MEC02's data-centre category to its total-metered category for the same quarter. It protects against division by zero and does not repeat quarterly values on higher-frequency observations.

## Applying and loading

Apply the DDL in numeric order using the project's PostgreSQL role after a local database is configured. Do not apply database migrations from a routine ingestion run. Loader code must use transactions, run IDs, source checksums and idempotent upserts against the primary keys. Confirm the connection and permissions before attempting a live load.
