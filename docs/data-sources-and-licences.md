# Data sources, licences and acquisition

The primary raw acquisition has been run locally on 2026-12-01. Exact local files and checksums are listed in [data-inventory.md](data-inventory.md). The source registry is [config/sources.example.yaml](../config/sources.example.yaml). Recheck source metadata and current terms before refreshing or publishing data.

## Acquired sources

- CSO MEC02: PxStat JSON-stat, national quarterly data-centre, other-customer and total metered electricity consumption, in GWh.
- SEAI SEI01: PxStat JSON-stat annual energy balance, 1990–2025 when downloaded; the source page warns that methodology and coverage can change.
- EirGrid System Data Qtr Hourly 2026 V10: official XLSX workbook with 15-minute observations. Keep columns with Republic of Ireland, Northern Ireland and all-island scope distinct.
- Met Éireann Dublin (Glasnevin) daily observations: one station, daily precipitation and temperature fields.
- Met Éireann Dublin Airport daily observations: one station, daily precipitation, temperature, wind and other fields. Preserve source indicator columns.

This is a focused initial dataset set. It does not represent every available station or provider product. Provisional source-grain transformations and quality reports have been generated, but no data has been loaded into a database.

## Acquisition and manifests

The CLI keeps exact source bytes under `data/raw/<source_id>/<UTC run timestamp>/` and writes a JSON manifest with source URL, resolved URL, retrieval time, source update time when available, file size, SHA-256, licence and attribution. Raw data is excluded from Git.

Run an individual source capture with:

```powershell
$env:PYTHONPATH = "src"
python -m energy_intel ingest-cso-mec02
python -m energy_intel ingest-reference-sources --source seai_sei01
python -m energy_intel ingest-reference-sources --source eirgrid_system_data_qtr_hourly
python -m energy_intel ingest-reference-sources --source met_dublin_glasnevin
python -m energy_intel ingest-reference-sources --source met_dublin_airport_daily
```

The values above are stored independently, preserving each provider's grain and scope. Acquiring them does not by itself validate a metric, prove a relationship or grant permission to republish raw extracts.

## Data licensing and attribution

CSO statistical information and SEAI SEI01 are catalogued under Creative Commons Attribution 4.0. Attribute the originating provider and dataset; indicate modifications. See the [CSO copyright policy](https://www.cso.ie/en/aboutus/whoweare/copyrightpolicy/) and [SEAI's Energy Balance dataset](https://data.gov.ie/dataset/sei01-energy-balance).

The EirGrid Group Open Data Licence allows reuse for datasets covered by it subject to the stated conditions. Use the exact credit `Supported by EirGrid Group Data`; protect logos and trademarks and do not imply endorsement. Confirm that any individual EirGrid report is covered before publication.

Met Éireann datasets in this acquisition use CC BY 4.0 and require the statements below for publication or redistribution. If the material is modified, say so and identify prior modifications where applicable.

- Copyright Met Éireann
- Source www.met.ie
- This data is published under a Creative Commons Attribution 4.0 International (CC BY 4.0). https://creativecommons.org/licenses/by/4.0/
- Met Éireann does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use.

## Source caveats

EirGrid's system workbook contains geographically distinct series and a GMT offset field. Resolve timestamp conventions and daylight-saving periods before aligning with weather. The weather files are local station observations, not national averages. The SEAI balance is annual and cannot be expanded to quarter-hour or daily observations. CSO revisions and statistical identification methodology must be considered when interpreting its data-centre series.

