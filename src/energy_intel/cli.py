"""Project command line interface."""

import argparse
import logging
from pathlib import Path

from energy_intel import __version__
from energy_intel.extract.catalog import SOURCES, download_reference_sources
from energy_intel.extract.cso_mec02 import ingest_cso_mec02
from energy_intel.load.postgres import SOURCE_FILES, initialize_database, load_all, load_processed_source
from energy_intel.transform.standardize import transform_all


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="energy-intel",
        description="Ireland Energy & Data Centre Intelligence project tools",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")

    capture_cso = commands.add_parser(
        "ingest-cso-mec02",
        help="capture the official CSO MEC02 JSON-stat response into the raw layer",
    )
    capture_cso.add_argument("--output", type=Path, default=Path("data/raw"))
    capture_cso.add_argument("--timeout", type=int, default=30)

    capture_sources = commands.add_parser(
        "ingest-reference-sources",
        help="capture reviewed EirGrid, Met Éireann and SEAI source files",
    )
    capture_sources.add_argument("--output", type=Path, default=Path("data/raw"))
    capture_sources.add_argument("--timeout", type=int, default=60)
    capture_sources.add_argument("--source", choices=sorted(SOURCES))

    transform = commands.add_parser(
        "transform-raw",
        help="standardize the current CSO, SEAI, EirGrid and Met Éireann raw files",
    )
    transform.add_argument("--input", type=Path, default=Path("data/raw"))
    transform.add_argument("--output", type=Path, default=Path("data/processed"))

    commands.add_parser(
        "db-init", help="apply checked-in PostgreSQL schema and analytics DDL"
    )
    load = commands.add_parser(
        "load-processed", help="idempotently load processed CSVs into PostgreSQL"
    )
    load.add_argument("--source", choices=sorted(SOURCE_FILES))
    load.add_argument("--input", type=Path, default=Path("data/processed"))

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.command == "ingest-cso-mec02":
        run_dir = ingest_cso_mec02(args.output, timeout=args.timeout)
        print(f"Raw source saved to {run_dir}")
    elif args.command == "ingest-reference-sources":
        selected = [args.source] if args.source else None
        outcomes = download_reference_sources(
            args.output, timeout=args.timeout, source_ids=selected
        )
        for source_id, outcome in outcomes.items():
            print(f"{source_id}: {outcome}")
        if any(outcome.startswith("FAILED:") for outcome in outcomes.values()):
            raise SystemExit(1)
    elif args.command == "transform-raw":
        results = transform_all(args.input, args.output)
        for result in results:
            print(
                f"{result['source_id']}: accepted={result['accepted_rows']} "
                f"rejected={result['rejected_rows']} duplicates={result['duplicate_key_rows']} "
                f"duplicate_ties={result['duplicate_key_tie_rows']} "
                f"blank_cells={result['blank_cells']}"
            )
    elif args.command == "db-init":
        applied = initialize_database()
        print(f"Applied {len(applied)} SQL files: {', '.join(applied)}")
    elif args.command == "load-processed":
        results = (
            [load_processed_source(args.source, args.input)]
            if args.source
            else load_all(args.input)
        )
        for result in results:
            print(
                f"{result['source_id']}: status={result['status']} "
                f"loaded={result['rows_loaded']} rejected={result['rows_rejected']} "
                f"run_id={result['run_id']}"
            )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

