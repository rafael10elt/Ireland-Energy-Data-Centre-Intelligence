"""Capture the original CSO MEC02 publication and write a retrieval manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from energy_intel import __version__

SOURCE_ID = "cso_mec02"
SOURCE_URL = (
    "https://ws.cso.ie/public/api.restful/"
    "PxStat.Data.Cube_API.ReadDataset/MEC02/JSON-stat/2.0/en"
)
USER_AGENT = f"ireland-energy-data-centre-intelligence/{__version__}"


def ingest_cso_mec02(output_root: Path, timeout: int = 30) -> Path:
    """Download MEC02 JSON-stat, preserve exact response bytes, and write a manifest.

    This is raw acquisition only. It does not transform or load observations.
    Each run gets a unique UTC directory so prior source responses remain immutable.
    """
    retrieved_at = datetime.now(timezone.utc)
    run_stamp = retrieved_at.strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = output_root / SOURCE_ID / run_stamp

    request = urllib.request.Request(
        SOURCE_URL,
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw_bytes = response.read()
        content_type = response.headers.get("Content-Type", "")
        final_url = response.geturl()

    payload = json.loads(raw_bytes)
    if payload.get("class") != "dataset" or payload.get("id") is None:
        raise ValueError("CSO response is not a recognised JSON-stat dataset")
    if payload.get("id") != ["STATISTIC", "TLIST(Q1)", "C03907V04659"]:
        raise ValueError("CSO MEC02 dimensions changed; inspect the response before use")

    run_dir.mkdir(parents=True, exist_ok=False)
    raw_path = run_dir / "MEC02.json"
    raw_path.write_bytes(raw_bytes)
    manifest = {
        "source_id": SOURCE_ID,
        "provider": "Central Statistics Office, Ireland",
        "dataset": "Data Centres Metered Electricity Consumption (MEC02)",
        "source_url": SOURCE_URL,
        "resolved_url": final_url,
        "retrieved_at_utc": retrieved_at.isoformat(),
        "content_type": content_type,
        "file_name": raw_path.name,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "byte_count": len(raw_bytes),
        "period_count": len(payload["dimension"]["TLIST(Q1)"]["category"]["index"]),
        "row_count": len(payload["value"]),
        "source_updated_at": payload.get("updated"),
        "licence": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Source: Central Statistics Office, Ireland (CSO); dataset MEC02",
        "run_status": "raw_acquisition_succeeded",
        "transformed": False,
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    logging.info(
        "Raw source captured: source_id=%s rows=%d sha256=%s",
        SOURCE_ID,
        manifest["row_count"],
        manifest["sha256"],
    )
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture official CSO MEC02 source data")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw"),
        help="Raw data root (default: data/raw)",
    )
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_dir = ingest_cso_mec02(args.output, timeout=args.timeout)
    print(f"Raw source saved to {run_dir}")


if __name__ == "__main__":
    main()



