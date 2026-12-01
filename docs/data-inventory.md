# Local raw and processed data inventory

Downloaded and transformed on 2026-12-01. Raw files and processed CSVs are excluded from Git by `.gitignore`; this tracked inventory records the files, coverage and checksums needed to review the local acquisition. Each raw source directory contains its acquisition `manifest.json`; each processed source directory contains `quality.json` and any rejected-row file.

## Raw files

| Source | File | Coverage / grain confirmed | Size | SHA-256 |
| --- | --- | --- | ---: | --- |
| CSO MEC02 | `data/raw/cso_mec02/20261201T224158727745Z/MEC02.json` | 2015-Q1–2025-Q4; 44 quarters × 3 categories = 132 observations; GWh | 4,185 B | `94ef02b160d08fa977a211d56659c18c70aaf8aa7e7187d2b066fe98f94dc219` |
| SEAI SEI01 | `data/raw/seai_sei01/20261201T224459164551Z/SEI01.json` | 1990–2025; annual energy-balance table; 117,216 value cells across dimensions | 508,280 B | `5370c8ed48224e13f505b0f2ba51d5b5d9ba579868b45dafe45db63bcd7798d5` |
| EirGrid System Data Qtr Hourly 2026 V10 | `data/raw/eirgrid_system_data_qtr_hourly/20261201T224542652983Z/System-Data-Qtr-Hourly-2026-V10.xlsx` | 2025-12-01–2026-09-30; 29,184 quarter-hour observations, one sheet | 11,224,399 B | `89b6fd784e71dd59e56476b911aeb0bed4eaadf9d9a3fa6f64459ad26da9ab64` |
| Met Éireann Dublin (Glasnevin) | `data/raw/met_dublin_glasnevin/20261201T224541910477Z/dly1823.csv` | Daily; through 2026-09-30; 53.370, -6.270 | 1,435,148 B | `d14e0a68c2d28aa5a43b487c428a6f1b230c5864a2f7f475812a1879c83200e7` |
| Met Éireann Dublin Airport | `data/raw/met_dublin_airport_daily/20261201T224838118333Z/dly532.csv` | Daily; through 2026-10-31; 53.428, -6.241 | 3,041,493 B | `438374f8c34249412935438f8e903ce8e9f29672794245d84661d4913f7f51a3` |

## Provisional transformed outputs

| Source | Output | Accepted | Rejected | Quality details |
| --- | --- | ---: | ---: | --- |
| CSO MEC02 | `data/processed/cso_mec02/cso_mec02.csv` | 132 | 0 | 44 periods × 3 groups, no missing values or duplicate keys. |
| SEAI SEI01 | `data/processed/seai_sei01/seai_sei01.csv` | 117,216 | 0 | 1990–2025, units retained as ktoe. |
| EirGrid | `data/processed/eirgrid_system_data_qtr_hourly/eirgrid_system_data.csv` | 29,184 | 0 | DateTime serial and GMT offset retained as composite key. |
| Met Éireann Glasnevin | `data/processed/met_dublin_glasnevin/met_dublin_glasnevin.csv` | 31,257 | 8,000 | 7,989 less-complete duplicates and 11 equal-completeness ties quarantined; raw file preserved. |
| Met Éireann Dublin Airport | `data/processed/met_dublin_airport_daily/met_dublin_airport_daily.csv` | 30,985 | 0 | Daily station observations; blanks remain blank. |

The full checksums and quality results remain in the local manifests and `quality.json` files. Read [data-quality.md](data-quality.md) and [data-dictionary.md](data-dictionary.md) for the selection rule, field definitions and limitations.

## Handling and attribution

These are original source files and provisional source-grain CSVs, not joined analytical records. EirGrid series cover Republic, Northern Ireland and all-island geographies; retain them separately. Met Éireann series are individual station observations, not national averages. SEAI values are annual and cannot be expanded to daily or sub-daily records.

CSO/MEC02 and SEAI/SEI01 use CC BY 4.0 attribution. EirGrid data is subject to its Open Data Licence where the downloaded dataset is covered; include the exact credit `Supported by EirGrid Group Data`. Met Éireann outputs must carry its attribution and licence statements as listed in [data-sources-and-licences.md](data-sources-and-licences.md). Raw acquisition files and intermediate outputs remain excluded from Git.

