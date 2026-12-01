# Data quality plan and initial results

Initial transformations were run on the five downloaded datasets on 2026-12-01. Results are provisional and stored as `quality.json` in each `data/processed/<source_id>/` directory.

| Source | Received | Accepted | Rejected | Duplicate keys | Blank cells |
| --- | ---: | ---: | ---: | ---: | ---: |
| CSO MEC02 | 132 | 132 | 0 | 0 | 0 |
| SEAI SEI01 | 117,216 | 117,216 | 0 | 0 | 0 |
| EirGrid System Data | 29,184 | 29,184 | 0 | 0 | 0 |
| Met Éireann Dublin (Glasnevin) | 39,257 | 31,257 | 8,000 | 8,000 | 70,298 |
| Met Éireann Dublin Airport | 30,985 | 30,985 | 0 | 0 | 60,985 |

## Rules applied so far

- JSON-stat: verify declared dimension-size product equals the value-array length; preserve dimension codes and labels; reject missing or non-finite numeric values; identify duplicate dimension keys.
- EirGrid workbook: verify XLSX archive and expected worksheet/header, validate DateTime serials, preserve the GMT offset and use both fields as the row key. Four serials pair with different offsets; both observations are retained pending timezone interpretation.
- Met Éireann: parse station metadata and field definitions, validate date and row width, use date as station-series key, preserve observation-indicator fields, and count blanks without filling them.
- Duplicate Glasnevin dates: where the source has two records for a date, retain the record with more nonblank fields and quarantine the less complete record as `duplicate_key_less_complete`. For 11 ties with equal completeness, keep the first source occurrence and quarantine the other as `duplicate_key_equal_completeness_first_kept`. The raw source is unchanged and all rejected rows remain reviewable.

## Interpretation limits

The blank-cell counts in the Met Éireann files reflect source fields that are unavailable for some records; they are not automatically errors and must not be filled with zero. The duplicate-row selection rule is a documented provisional choice and should be reviewed against the source's release notes before analysis. No range, unit conversion, reconciliation against external publications, or timestamp conversion has been applied yet. See the [data dictionary](data-dictionary.md) for field meanings and caveats.


