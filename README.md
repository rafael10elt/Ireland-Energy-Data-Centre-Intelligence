# Ireland Energy & Data Centre Intelligence

An independent, evidence-led analytics project exploring electricity demand, data centre consumption, renewable generation and weather patterns in the Republic of Ireland. The project follows the [roadmap](Ireland_Energy_Data_Centre_Intelligence_Roadmap.html) as its source of truth.

> **Status: Initial acquisition, standardization and PostgreSQL loader are prepared.** Five official source files have been downloaded, preserved and transformed into provisional source-grain CSVs. DDL, an idempotent loader and a quarterly CSO share view are ready, but the schema has not been applied and no database load or analytical finding has been validated.

## Project goals

- Build a reproducible pipeline from official, documented public datasets.
- Preserve source files and record retrieval metadata, checksums and lineage.
- Model source data in PostgreSQL at its published grain, with explicit units, geography and time handling.
- Apply visible quality checks, quarantine invalid rows and reconcile outputs with publications.
- Analyse energy demand, data centre consumption, renewables and weather without overstating causality.
- Deliver documented Power BI reporting after the underlying data is validated.

## Scope and evidence rules

The default geography is the Republic of Ireland. All-Island observations must remain explicitly labelled and must not be mixed silently with Republic-only statistics. The initial data inventory lists the acquired datasets, file coverage and checksums.

Treat published facts, calculated measures, statistical associations, hypotheses and interpretation as distinct. Correlation does not establish causation; national aggregates do not prove a local grid constraint; and annual or quarterly values must never be expanded into fabricated hourly observations. This is an independent portfolio project, not an official product or endorsement by any data provider.

Use public/licensed aggregate data only. Do not ingest personal, household, employee, customer or confidential site-level data. Keep credentials outside version control.

## Data acquired

- CSO MEC02: quarterly metered electricity consumption by data centres, other customers and total, 2015–2025.
- SEAI SEI01: annual energy balance, 1990–2025.
- EirGrid System Data Qtr Hourly 2026 V10: 15-minute system series from 2025-12-01 to 2026-09-30.
- Met Éireann Dublin (Glasnevin) and Dublin Airport daily station observations. The airport dataset includes temperature, precipitation and wind; both remain station-level data.

Files are under `data/raw/`, excluded from Git, and paired with acquisition manifests. See the [data inventory](docs/data-inventory.md) for paths, sizes, checksums and coverage; the [data dictionary](docs/data-dictionary.md) describes transformed fields; [quality notes](docs/data-quality.md) record rejected rows and limitations; [source notes](docs/data-sources-and-licences.md) describe licences and scope.

## Architecture

Official sources → extract and preserve raw files → staging and canonical transformations → PostgreSQL (`raw`, `staging`, `curated`, `analytics`) → quality and reconciliation → Power BI → project site.

The acquisition adapters preserve original files, calculate SHA-256 checksums and save source/retrieval/licence metadata. The first transformation writes source-grain CSVs and quality summaries, including rejected duplicate rows. Data has not been loaded into PostgreSQL. Scheduling is deferred until database loads and reruns are reliable.

## Repository map

```text
config/                 Example source registry
 data/                  Local data zones (raw/staging/processed ignored by Git)
docs/                   Requirements, architecture, governance, inventory and runbook
notebooks/              Exploratory analysis (after validated data is available)
powerbi/                Power BI deliverables
reports/figures/        Generated figures
sql/                    DDL and SQL by model layer
src/energy_intel/       Python package and source adapters
tests/                  Unit, integration and data-quality checks
```

See the roadmap for the full proposed structure and phase exit criteria.

## Getting started

Requires Python 3.11 or newer. From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,db]"
Copy-Item .env.example .env
$env:PYTHONPATH = "src"
python -m energy_intel --help
```

For a step-by-step explanation of how source files were downloaded, transformed and quality-checked—and why Docker is only needed for the optional PostgreSQL step—see the [pipeline creation guide](docs/guia-criacao-pipeline.md). Use the [pipeline runbook](docs/pipeline-runbook.md) as the concise operational command reference. Do not publish raw files without checking each provider's conditions.

## Attribution and licences

CSO statistical information and SEAI SEI01 use CC BY 4.0. Attribute the provider and dataset, and identify modifications. EirGrid datasets covered by its Open Data Licence require this exact credit:

> Supported by EirGrid Group Data

Met Éireann datasets require the following statements in published or redistributed outputs:

> Copyright Met Éireann. Source www.met.ie. This data is published under a Creative Commons Attribution 4.0 International (CC BY 4.0): https://creativecommons.org/licenses/by/4.0/. Met Éireann does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use.

If Met Éireann data is modified, indicate that it has been modified and identify previous modifications where applicable. Do not use provider logos or imply endorsement.

## Limitations

The downloaded data has not been normalized, reconciled, joined or quality assessed beyond basic file structure. EirGrid series contain multiple geographic scopes; the Dublin weather datasets represent two individual stations. SEAI values are annual, CSO values are quarterly and the EirGrid workbook is quarter-hourly; only properly aligned comparisons should be analyzed.

## Licence

Project code and documentation licence is not yet selected. Source data remains subject to each provider's terms and licence.
