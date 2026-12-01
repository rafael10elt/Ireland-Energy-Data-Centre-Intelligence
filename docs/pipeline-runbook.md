# Pipeline runbook

## Current status

Raw acquisition and initial standardization have been completed for CSO MEC02, SEAI SEI01, the EirGrid System Data Qtr Hourly 2026 V10 workbook, and daily Met Éireann CSVs for Dublin (Glasnevin) and Dublin Airport. Each raw capture has a manifest with URL, timestamp, checksum, licence and attribution. See [data-inventory.md](data-inventory.md) for local paths and outcomes.

The transform command writes provisional source-grain CSVs under `data/processed/` and quality summaries under each source folder. The 8,000 repeated Glasnevin dates are quarantined using the documented completeness/tie rule. Initial PostgreSQL schemas, an idempotent CSV loader and curated table definitions are implemented but have not been applied or run. No data has been loaded into a database and no analytical findings have been validated.

## Install database support

```powershell
python -m pip install -e ".[db]"
Copy-Item .env.example .env
```

Replace the password placeholders in `.env`; keep this local file uncommitted. The loader reads `DATABASE_URL` from the process environment or `.env` and never prints it.

## Initialize PostgreSQL

The included Compose service provides a local PostgreSQL instance. Start it and wait until it is healthy:

```powershell
docker compose up -d
```

Apply the checked-in DDL in order using the project's database role:

```powershell
$env:PYTHONPATH = "src"
python -m energy_intel db-init
```

This applies `sql/ddl/*.sql` and then `sql/analytics/*.sql` in one transaction. Re-running is safe because the DDL uses `IF NOT EXISTS` or `CREATE OR REPLACE VIEW`. The schema is not initialized automatically by a load command.

## Reacquire data

Requires Python 3.11+. From the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m energy_intel ingest-cso-mec02
python -m energy_intel ingest-reference-sources --source seai_sei01
python -m energy_intel ingest-reference-sources --source eirgrid_system_data_qtr_hourly
python -m energy_intel ingest-reference-sources --source met_dublin_glasnevin
python -m energy_intel ingest-reference-sources --source met_dublin_airport_daily
```

Each acquisition run is written to a new UTC-stamped folder. Do not edit source files in place. If a provider changes its dimensions or structure, inspect the change before updating the adapter.

## Transform and review quality

```powershell
$env:PYTHONPATH = "src"
python -m energy_intel transform-raw
```

This selects the newest local raw capture for each source and rewrites provisional CSVs and `quality.json` summaries. Review rejected records and provider metadata before proceeding to SQL. Raw data remains unchanged.

## Load into PostgreSQL

First review the source quality summaries. Then load one source at a time:

```powershell
python -m energy_intel load-processed --source cso_mec02
```

To load every source in registry order:

```powershell
python -m energy_intel load-processed
```

Accepted rows are staged with a run ID and upserted into curated tables using stable business keys. Rejected rows are recorded in `raw.etl_rejected_records`. A source with quarantined rows gets a `partial` run status; blank measurements create a warning result and remain blank. Re-running is safe for curated rows; staging and operational lineage are retained per run.

## Full pipeline sequence still planned

1. Read validated source registry and run parameters.
2. Create a run ID and start record.
3. Check source availability and expected schema.
4. Preserve source artifact; record URL, retrieval time, checksum and counts.
5. Validate schema, types, timestamps, units and geography.
6. Transform to canonical records and run quality checks.
7. Quarantine invalid rows with reason codes.
8. Load staging and idempotently upsert curated data.
9. Reconcile counts and aggregates with source publications.
10. Record success, partial success or failure, errors and freshness.

The PostgreSQL loader is implemented but has not been run because no database connection is configured in this environment. Retry/backfill tooling and scheduling remain future work.

