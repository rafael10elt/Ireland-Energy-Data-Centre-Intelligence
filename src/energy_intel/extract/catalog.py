"""Download reviewed reference datasets and preserve their original files."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from energy_intel import __version__

SOURCES = {
    "seai_sei01": {
        "provider": "Sustainable Energy Authority of Ireland (SEAI)",
        "dataset": "Energy Balance (SEI01)",
        "url": "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/SEI01/JSON-stat/2.0/en",
        "filename": "SEI01.json",
        "licence": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": ["Source: Sustainable Energy Authority of Ireland (SEAI), dataset SEI01"],
        "expected": "jsonstat",
    },
    "met_dublin_glasnevin": {
        "provider": "Met Éireann",
        "dataset": "Dublin (Glasnevin) daily climate observations",
        "url": "https://clidata.met.ie/cli/climate_data/webdata/dly1823.csv",
        "filename": "dly1823.csv",
        "licence": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": [
            "Copyright Met Éireann",
            "Source www.met.ie",
            "This data is published under a Creative Commons Attribution 4.0 International (CC BY 4.0). https://creativecommons.org/licenses/by/4.0/",
            "Met Éireann does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use.",
        ],
        "expected": "csv",
    },
    "met_dublin_airport_daily": {
        "provider": "Met Éireann",
        "dataset": "Dublin Airport Daily Data",
        "url": "https://clidata.met.ie/cli/climate_data/webdata/dly532.csv",
        "filename": "dly532.csv",
        "licence": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": [
            "Copyright Met Éireann",
            "Source www.met.ie",
            "This data is published under a Creative Commons Attribution 4.0 International (CC BY 4.0). https://creativecommons.org/licenses/by/4.0/",
            "Met Éireann does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use.",
        ],
        "expected": "csv",
    },
    "eirgrid_system_data_qtr_hourly": {
        "provider": "EirGrid",
        "dataset": "System Data Qtr Hourly (2026 V10)",
        "url": "https://www.eirgrid.ie/sites/default/files/publications/System-Data-Qtr-Hourly-2026-V10.xlsx",
        "filename": "System-Data-Qtr-Hourly-2026-V10.xlsx",
        "licence": "EirGrid Group Open Data Licence",
        "licence_url": "https://www.smartgriddashboard.com/ZDYWZqEcUgUcSEYbALFxw%3D%3D/open-data-license/",
        "attribution": ["Supported by EirGrid Group Data"],
        "expected": "xlsx",
    },
}


def _validate(payload: bytes, kind: str) -> dict:
    if kind == "jsonstat":
        data = json.loads(payload)
        if data.get("class") != "dataset" or not data.get("id"):
            raise ValueError("Response is not a JSON-stat dataset")
        return {
            "dimension_ids": data["id"],
            "source_updated_at": data.get("updated"),
            "observation_count": len(data.get("value", [])),
        }
    if kind == "xlsx":
        if not payload.startswith(b"PK\x03\x04"):
            raise ValueError("Response is not an XLSX/ZIP workbook")
        if not zipfile.is_zipfile(io.BytesIO(payload)):
            raise ValueError("XLSX archive failed ZIP integrity check")
        return {"zip_valid": True}
    if kind == "csv":
        if not payload or b"\n" not in payload[:4096]:
            raise ValueError("Response does not look like a CSV file")
        return {"metadata_preview": payload.splitlines()[:3][0].decode("utf-8-sig", errors="replace")}
    raise ValueError(f"Unsupported source format: {kind}")


def download_source(source_id: str, output_root: Path, timeout: int = 60) -> Path:
    """Download a single catalogued source and write its exact bytes and manifest."""
    source = SOURCES[source_id]
    retrieved_at = datetime.now(timezone.utc)
    request = urllib.request.Request(
        source["url"],
        headers={"Accept": "*/*", "User-Agent": f"energy-intel/{__version__}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read()
        content_type = response.headers.get("Content-Type", "")
        final_url = response.geturl()
    validation = _validate(payload, source["expected"])

    run_stamp = retrieved_at.strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = output_root / source_id / run_stamp
    run_dir.mkdir(parents=True, exist_ok=False)
    file_path = run_dir / source["filename"]
    file_path.write_bytes(payload)
    manifest = {
        "source_id": source_id,
        "provider": source["provider"],
        "dataset": source["dataset"],
        "source_url": source["url"],
        "resolved_url": final_url,
        "retrieved_at_utc": retrieved_at.isoformat(),
        "content_type": content_type,
        "file_name": file_path.name,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "byte_count": len(payload),
        "licence": source["licence"],
        "licence_url": source["licence_url"],
        "attribution": source["attribution"],
        "validation": validation,
        "run_status": "raw_acquisition_succeeded",
        "transformed": False,
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    logging.info("Captured %s (%d bytes)", source_id, len(payload))
    return run_dir


def download_reference_sources(
    output_root: Path, timeout: int = 60, source_ids: list[str] | None = None
) -> dict[str, str]:
    """Attempt each reviewed reference source and report per-source outcomes."""
    outcomes: dict[str, str] = {}
    for source_id in source_ids if source_ids is not None else SOURCES:
        try:
            outcomes[source_id] = str(download_source(source_id, output_root, timeout))
        except Exception as exc:  # Continue independent acquisitions if one provider fails.
            outcomes[source_id] = f"FAILED: {type(exc).__name__}: {exc}"
            logging.exception("Could not capture %s", source_id)
    return outcomes
