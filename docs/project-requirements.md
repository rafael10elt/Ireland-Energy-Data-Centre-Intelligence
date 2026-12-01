# Project requirements and questions

This document tracks the analytical scope from the roadmap. Metric definitions and source feasibility are open until official datasets are inspected.

## Business questions

- BQ-01: How has electricity demand evolved by period and geography?
- BQ-02: How has data centre electricity consumption changed over its published history?
- BQ-03: What share of measured electricity consumption is attributable to data centres, using aligned definitions and periods?
- BQ-04: How does renewable generation contribute to supply, including relevant dispatch-down measures?
- BQ-05: How are weather variables associated with demand and generation at a defensible time and geographic grain?
- BQ-06: What do official planning and regulatory publications say about capacity challenges?

## Interpretation safeguards

Correlation does not prove causation. National aggregates cannot prove a local constraint. A single station may not represent all Ireland or wind-farm conditions. Never manufacture higher-frequency observations from annual or quarterly totals. Clearly label assumptions, scope and limitations.

## Open requirements

- Inspect exact candidate datasets and schemas.
- Record periods, frequency, units, geography, cadence and missingness.
- Define denominator and numerator before calculating data-centre share.
- Validate licences, attribution and redistribution conditions.
- Confirm local PostgreSQL configuration and eventual Power BI interface.
