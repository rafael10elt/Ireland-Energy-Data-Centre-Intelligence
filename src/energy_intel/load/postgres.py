"""PostgreSQL schema initialization and idempotent loads from processed CSVs."""

from __future__ import annotations

import csv
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

SOURCE_FILES = {
    "cso_mec02": "cso_mec02.csv",
    "seai_sei01": "seai_sei01.csv",
    "eirgrid_system_data_qtr_hourly": "eirgrid_system_data.csv",
    "met_dublin_glasnevin": "met_dublin_glasnevin.csv",
    "met_dublin_airport_daily": "met_dublin_airport_daily.csv",
}
SOURCE_METADATA = {
    "cso_mec02": ("quarterly", "Republic of Ireland, national", "GWh", "annual release"),
    "seai_sei01": ("annual", "Republic of Ireland, national", "ktoe", "annual release"),
    "eirgrid_system_data_qtr_hourly": (
        "15-minute intervals",
        "Republic of Ireland, Northern Ireland and all-island series",
        "source-defined",
        "versioned report; inspect source before refresh",
    ),
    "met_dublin_glasnevin": (
        "daily", "Dublin (Glasnevin) station", "multiple source-defined units", "refresh when source changes"
    ),
    "met_dublin_airport_daily": (
        "daily", "Dublin Airport station", "multiple source-defined units", "monthly source update"
    ),
}


def _database_url() -> str:
    value = os.environ.get("DATABASE_URL", "").strip()
    if value:
        return value
    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, separator, raw = line.partition("=")
            if separator and key.strip() == "DATABASE_URL":
                value = raw.strip().strip("\"'")
                if value:
                    return value
    raise RuntimeError("DATABASE_URL is unset; configure it in the environment or local .env")


def _connect():
    try:
        import psycopg2
    except ImportError as exc:
        raise RuntimeError("Install the database extra with: python -m pip install -e '.[db]'") from exc
    return psycopg2.connect(_database_url())


def initialize_database(sql_root: Path = Path("sql")) -> list[str]:
    """Apply checked-in DDL and analytics SQL in one transaction."""
    files = sorted((sql_root / "ddl").glob("*.sql")) + sorted(
        (sql_root / "analytics").glob("*.sql")
    )
    if not files:
        raise FileNotFoundError(f"No migration SQL found under {sql_root}")
    conn = _connect()
    try:
        with conn:
            with conn.cursor() as cur:
                for sql_file in files:
                    cur.execute(sql_file.read_text(encoding="utf-8-sig"))
    finally:
        conn.close()
    return [path.name for path in files]


def _insert_registry(cur, source_id: str, manifest: dict) -> None:
    frequency, geography, units, refresh = SOURCE_METADATA[source_id]
    cur.execute(
        """INSERT INTO raw.data_source_registry
           (source_id, provider, dataset_name, dataset_url, frequency,
            geographic_scope, units, licence_name, licence_url,
            required_attribution, last_checked_at, refresh_expectation, metadata)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (source_id) DO UPDATE SET
             provider=EXCLUDED.provider, dataset_name=EXCLUDED.dataset_name,
             dataset_url=EXCLUDED.dataset_url, licence_name=EXCLUDED.licence_name,
             licence_url=EXCLUDED.licence_url,
             required_attribution=EXCLUDED.required_attribution,
             last_checked_at=EXCLUDED.last_checked_at,
             metadata=EXCLUDED.metadata""",
        (
            source_id,
            manifest["provider"],
            manifest["dataset"],
            manifest["source_url"],
            frequency,
            geography,
            units,
            manifest.get("licence"),
            manifest.get("licence_url"),
            "; ".join(manifest.get("attribution", []))
            if isinstance(manifest.get("attribution"), list)
            else manifest.get("attribution"),
            datetime.now(timezone.utc),
            refresh,
            json.dumps({"validation": manifest.get("validation", {})}),
        ),
    )


def _manifest_for(quality: dict) -> tuple[Path, dict]:
    source_path = Path(quality["source_file"])
    manifest_path = source_path.parent / "manifest.json"
    return source_path, json.loads(manifest_path.read_text(encoding="utf-8"))


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _stage(cur, run_id: str, source_id: str, rows: list[dict]) -> None:
    from psycopg2.extras import Json, execute_values

    values = [(run_id, source_id, index, Json(row)) for index, row in enumerate(rows, 1)]
    if values:
        execute_values(
            cur,
            """INSERT INTO staging.source_rows
               (run_id, source_id, source_row_number, source_record) VALUES %s""",
            values,
            page_size=2000,
        )


def _load_mec02(cur, rows: list[dict], sha: str) -> None:
    from psycopg2.extras import execute_values

    values = [
        (
            r["period_code"],
            r["consumption_group_code"],
            r["consumption_group"],
            Decimal(r["value_gwh"]),
            r["source_updated_at"] or None,
            sha,
        )
        for r in rows
    ]
    execute_values(
        cur,
        """INSERT INTO curated.cso_mec02_observation
           (period_code, consumption_group_code, consumption_group, value_gwh,
            source_updated_at, source_sha256) VALUES %s
           ON CONFLICT (period_code, consumption_group_code) DO UPDATE SET
             consumption_group=EXCLUDED.consumption_group,
             value_gwh=EXCLUDED.value_gwh, source_updated_at=EXCLUDED.source_updated_at,
             source_sha256=EXCLUDED.source_sha256, loaded_at=now()""",
        values,
        page_size=2000,
    )


def _load_seai(cur, rows: list[dict], sha: str) -> None:
    from psycopg2.extras import execute_values

    values = [
        (
            r["energy_flow_code"], r["energy_flow"], int(r["year"]),
            r["fuel_type_code"], r["fuel_type"], Decimal(r["value_ktoe"]),
            r["source_updated_at"] or None, sha,
        )
        for r in rows
    ]
    execute_values(
        cur,
        """INSERT INTO curated.seai_sei01_observation
           (energy_flow_code, energy_flow, year, fuel_type_code, fuel_type,
            value_ktoe, source_updated_at, source_sha256) VALUES %s
           ON CONFLICT (energy_flow_code, year, fuel_type_code) DO UPDATE SET
             energy_flow=EXCLUDED.energy_flow, fuel_type=EXCLUDED.fuel_type,
             value_ktoe=EXCLUDED.value_ktoe, source_updated_at=EXCLUDED.source_updated_at,
             source_sha256=EXCLUDED.source_sha256, loaded_at=now()""",
        values,
        page_size=2000,
    )


def _load_eirgrid(cur, rows: list[dict], sha: str) -> None:
    from psycopg2.extras import Json, execute_values

    values = []
    for row in rows:
        metrics = {
            key: value
            for key, value in row.items()
            if key not in {"datetime_excel_serial", "gmt_offset"}
        }
        values.append(
            (Decimal(row["datetime_excel_serial"]), int(row["gmt_offset"]), Json(metrics), sha)
        )
    execute_values(
        cur,
        """INSERT INTO curated.eirgrid_system_observation
           (datetime_excel_serial, gmt_offset, metrics, source_sha256) VALUES %s
           ON CONFLICT (datetime_excel_serial, gmt_offset) DO UPDATE SET
             metrics=EXCLUDED.metrics, source_sha256=EXCLUDED.source_sha256, loaded_at=now()""",
        values,
        page_size=1000,
    )


def _load_weather(cur, source_id: str, rows: list[dict], sha: str) -> None:
    from psycopg2.extras import Json, execute_values

    values = []
    indicator_codes = {
        "imaxdy", "imindy", "igmin", "irrd", "iffhm", "iddhm", "iffhg",
        "ind_irrd", "ind_imaxdy", "ind_imindy", "ind_igmin",
    }
    for row in rows:
        meta_fields = {"station_name", "station_height", "latitude", "longitude", "date"}
        indicators = {k: v for k, v in row.items() if k in indicator_codes}
        observations = {
            k: v for k, v in row.items() if k not in meta_fields and k not in indicator_codes
        }
        values.append(
            (
                source_id,
                row["date"],
                row["station_name"],
                row.get("station_height") or None,
                Decimal(row["latitude"]) if row.get("latitude") else None,
                Decimal(row["longitude"]) if row.get("longitude") else None,
                Json(observations),
                Json(indicators),
                sha,
            )
        )
    execute_values(
        cur,
        """INSERT INTO curated.weather_daily_observation
           (source_id, observation_date, station_name, station_height, latitude, longitude,
            observations, quality_indicators, source_sha256) VALUES %s
           ON CONFLICT (source_id, observation_date) DO UPDATE SET
             station_name=EXCLUDED.station_name, station_height=EXCLUDED.station_height,
             latitude=EXCLUDED.latitude, longitude=EXCLUDED.longitude,
             observations=EXCLUDED.observations, quality_indicators=EXCLUDED.quality_indicators,
             source_sha256=EXCLUDED.source_sha256, loaded_at=now()""",
        values,
        page_size=1000,
    )


def _record_rejections(cur, run_id: str, source_id: str, processed_dir: Path) -> int:
    from psycopg2.extras import Json, execute_values

    path = processed_dir / f"{source_id}_rejected.csv"
    if not path.exists():
        return 0
    rows = _load_csv(path)
    values = [
        (run_id, source_id, index, row.get("reject_reason", "unspecified"), Json(row))
        for index, row in enumerate(rows, 1)
    ]
    if values:
        execute_values(
            cur,
            """INSERT INTO raw.etl_rejected_records
               (run_id, source_id, rejected_file_row_number, reason_code, source_record)
               VALUES %s""",
            values,
            page_size=1000,
        )
    return len(rows)


LOADERS = {
    "cso_mec02": _load_mec02,
    "seai_sei01": _load_seai,
    "eirgrid_system_data_qtr_hourly": _load_eirgrid,
}


def load_processed_source(source_id: str, processed_root: Path = Path("data/processed")) -> dict:
    if source_id not in SOURCE_FILES:
        raise ValueError(f"Unknown source_id: {source_id}")
    source_dir = processed_root / source_id
    quality = json.loads((source_dir / "quality.json").read_text(encoding="utf-8"))
    csv_path = source_dir / SOURCE_FILES[source_id]
    rows = _load_csv(csv_path)
    source_path, manifest = _manifest_for(quality)
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    conn = _connect()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO raw.etl_execution_log
                       (run_id, command_name, status, started_at, rows_read, metadata)
                       VALUES (%s, %s, 'running', %s, %s, %s)""",
                    (
                        run_id,
                        "load-processed",
                        started_at,
                        quality["received_rows"],
                        json.dumps({"source_id": source_id}),
                    ),
                )
        # Commit the run start separately so an interrupted load remains visible.
        with conn:
            with conn.cursor() as cur:
                _insert_registry(cur, source_id, manifest)
                cur.execute(
                    """INSERT INTO raw.etl_file_manifest
                       (run_id, source_id, source_url, resolved_url, file_path, file_name,
                        sha256, byte_count, retrieved_at, source_updated_at, content_type,
                        attribution, metadata)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        run_id, source_id, manifest["source_url"], manifest.get("resolved_url"),
                        str(source_path), manifest["file_name"], manifest["sha256"],
                        manifest["byte_count"], manifest["retrieved_at_utc"],
                        manifest.get("source_updated_at"), manifest.get("content_type"),
                        json.dumps(manifest.get("attribution", "")), json.dumps(manifest),
                    ),
                )
                _stage(cur, run_id, source_id, rows)
                rejected_count = _record_rejections(cur, run_id, source_id, source_dir)
                if source_id in LOADERS:
                    LOADERS[source_id](cur, rows, manifest["sha256"])
                else:
                    _load_weather(cur, source_id, rows, manifest["sha256"])
                run_status = "partial" if rejected_count else "succeeded"
                quality_status = (
                    "warning" if quality["blank_cells"] or rejected_count else "passed"
                )
                cur.execute(
                    """INSERT INTO raw.data_quality_results
                       (run_id, source_id, rule_code, status, rows_checked, rows_affected, details)
                       VALUES (%s,%s,'transform_quality_summary',%s,%s,%s,%s)""",
                    (
                        run_id, source_id, quality_status, quality["received_rows"],
                        quality["duplicate_key_rows"] + quality["blank_cells"], json.dumps(quality),
                    ),
                )
                cur.execute(
                    """UPDATE raw.etl_execution_log SET status=%s, completed_at=%s,
                       rows_loaded=%s, rows_rejected=%s WHERE run_id=%s""",
                    (run_status, datetime.now(timezone.utc), len(rows), rejected_count, run_id),
                )
    except Exception as exc:
        conn.rollback()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO raw.etl_execution_log
                           (run_id, command_name, status, started_at, completed_at,
                            rows_read, error_message, metadata)
                           VALUES (%s,'load-processed','failed',%s,%s,%s,%s,%s)
                           ON CONFLICT (run_id) DO UPDATE SET status='failed',
                            completed_at=EXCLUDED.completed_at, error_message=EXCLUDED.error_message""",
                        (
                            run_id,
                            started_at,
                            datetime.now(timezone.utc),
                            len(rows),
                            str(exc),
                            json.dumps({"source_id": source_id}),
                        ),
                    )
        finally:
            conn.close()
        raise
    else:
        conn.close()
    return {
        "run_id": run_id,
        "source_id": source_id,
        "rows_loaded": len(rows),
        "rows_rejected": rejected_count,
        "status": run_status,
    }


def load_all(processed_root: Path = Path("data/processed")) -> list[dict]:
    results = []
    for source_id in SOURCE_FILES:
        results.append(load_processed_source(source_id, processed_root))
    return results
