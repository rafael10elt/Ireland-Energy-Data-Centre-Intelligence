"""Standardize the downloaded source files and produce basic quality summaries."""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Callable

XLS_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _latest(root: Path, pattern: str) -> Path:
    paths = sorted(root.glob(pattern))
    if not paths:
        raise FileNotFoundError(f"No file matching {pattern} under {root}")
    return paths[-1]


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _finish(
    source_id: str,
    source_path: Path,
    output_root: Path,
    filename: str,
    rows: list[dict],
    rejected: list[dict],
    keys: list[str],
    notes: dict,
    prefer_completeness: bool = False,
) -> dict:
    received_blank_cells = sum(
        1
        for row in [*rows, *rejected]
        for value in row.values()
        if value is None or str(value).strip() == ""
    )
    seen: set[tuple] = set()
    unique: list[dict] = []
    duplicate_count = 0
    duplicate_tie_count = 0
    best: dict[tuple, dict] = {}
    if prefer_completeness:
        candidates = rows
        for row in rows:
            key = tuple(row.get(field, "") for field in keys)
            previous = best.get(key)
            nonblank = sum(value is not None and str(value).strip() != "" for value in row.values())
            previous_nonblank = (
                sum(value is not None and str(value).strip() != "" for value in previous.values())
                if previous is not None
                else -1
            )
            if nonblank > previous_nonblank:
                best[key] = row
        rows = []
        for row in candidates:
            key = tuple(row.get(field, "") for field in keys)
            if best[key] is row:
                rows.append(row)
            else:
                kept = best[key]
                row_fill = sum(value is not None and str(value).strip() != "" for value in row.values())
                kept_fill = sum(value is not None and str(value).strip() != "" for value in kept.values())
                reason = (
                    "duplicate_key_equal_completeness_first_kept"
                    if row_fill == kept_fill
                    else "duplicate_key_less_complete"
                )
                if row_fill == kept_fill:
                    duplicate_tie_count += 1
                rejected.append({**row, "reject_reason": reason})
                duplicate_count += 1
    for row in rows:
        key = tuple(row.get(field, "") for field in keys)
        if key in seen:
            rejected.append({**row, "reject_reason": "duplicate_business_key"})
            duplicate_count += 1
        else:
            seen.add(key)
            unique.append(row)
    rows = unique
    out_dir = output_root / source_id
    out_file = out_dir / filename
    _write(out_file, rows)
    if rejected:
        _write(out_dir / f"{Path(filename).stem}_rejected.csv", rejected)
    quality = {
        "source_id": source_id,
        "source_file": str(source_path),
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "output_file": str(out_file),
        "received_rows": len(rows) + len(rejected),
        "accepted_rows": len(rows),
        "rejected_rows": len(rejected),
        "duplicate_key_rows": duplicate_count,
        "duplicate_key_tie_rows": duplicate_tie_count,
        "blank_cells": sum(
            1 for row in rows for value in row.values() if value is None or str(value).strip() == ""
        ),
        "received_blank_cells": received_blank_cells,
        "key_columns": keys,
        "notes": notes,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "quality.json").write_text(
        json.dumps(quality, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return quality


def _codes(dimension: dict) -> list[str]:
    index = dimension["category"]["index"]
    return list(index) if isinstance(index, dict) else list(index)


def _label(dimension: dict, code: str) -> str:
    return dimension["category"].get("label", {}).get(code, code)


def transform_jsonstat(source_id: str, source_path: Path, output_root: Path) -> dict:
    dataset = json.loads(source_path.read_text(encoding="utf-8"))
    ids = dataset["id"]
    dims = dataset["dimension"]
    categories = [_codes(dims[dim_id]) for dim_id in ids]
    count = 1
    for values in categories:
        count *= len(values)
    if count != len(dataset["value"]):
        raise ValueError(f"JSON-stat size mismatch for {source_id}: {count} vs {len(dataset['value'])}")
    rows: list[dict] = []
    rejected: list[dict] = []
    for coordinate, value in zip(itertools.product(*categories), dataset["value"]):
        row = {}
        for dim_id, code in zip(ids, coordinate):
            key = dim_id.lower()
            row[f"{key}_code"] = code
            row[f"{key}_label"] = _label(dims[dim_id], code)
        stat_code = coordinate[0]
        row["value"] = "" if value is None else value
        row["unit"] = dims[ids[0]]["category"].get("unit", {}).get(stat_code, {}).get("label", "")
        row["source_updated_at"] = dataset.get("updated", "")
        if value is None:
            rejected.append({**row, "reject_reason": "missing_value"})
            continue
        try:
            number = float(value)
            if not (number == number and abs(number) != float("inf")):
                raise ValueError
        except (TypeError, ValueError):
            rejected.append({**row, "reject_reason": "invalid_numeric_value"})
            continue
        rows.append(row)
    if source_id == "cso_mec02":
        def cso_shape(row: dict) -> dict:
            shaped = {
                "period_code": row.get("tlist(q1)_code", ""),
                "quarter": row.get("tlist(q1)_label", ""),
                "consumption_group_code": row.get("c03907v04659_code", ""),
                "consumption_group": row.get("c03907v04659_label", ""),
                "value_gwh": row.get("value", ""),
                "source_updated_at": row.get("source_updated_at", ""),
            }
            if "reject_reason" in row:
                shaped["reject_reason"] = row["reject_reason"]
            return shaped
        rows = [cso_shape(row) for row in rows]
        rejected = [cso_shape(row) for row in rejected]
        keys = ["period_code", "consumption_group_code"]
    elif source_id == "seai_sei01":
        def seai_shape(row: dict) -> dict:
            shaped = {
                "energy_flow_code": row.get("c02405v02899_code", ""),
                "energy_flow": row.get("c02405v02899_label", ""),
                "year": row.get("tlist(a1)_label", ""),
                "fuel_type_code": row.get("c02404v02898_code", ""),
                "fuel_type": row.get("c02404v02898_label", ""),
                "value_ktoe": row.get("value", ""),
                "source_updated_at": row.get("source_updated_at", ""),
            }
            if "reject_reason" in row:
                shaped["reject_reason"] = row["reject_reason"]
            return shaped
        rows = [seai_shape(row) for row in rows]
        rejected = [seai_shape(row) for row in rejected]
        keys = ["energy_flow_code", "year", "fuel_type_code"]
    else:
        keys = [f"{dim_id.lower()}_code" for dim_id in ids]
    return _finish(
        source_id,
        source_path,
        output_root,
        f"{source_id}.csv",
        rows,
        rejected,
        keys,
        {"dimension_ids": ids, "source_updated_at": dataset.get("updated"), "source_value_count": len(dataset["value"])},
    )


def _cell_value(cell: ET.Element, shared: list[str]) -> str:
    value = cell.find(f"{{{XLS_NS}}}v")
    if value is None or value.text is None:
        inline = cell.find(f"{{{XLS_NS}}}is")
        return "" if inline is None else "".join(node.text or "" for node in inline.iter(f"{{{XLS_NS}}}t"))
    return shared[int(value.text)] if cell.attrib.get("t") == "s" else value.text


def _col_index(reference: str) -> int:
    letters = re.match(r"[A-Z]+", reference.upper()).group(0)
    result = 0
    for letter in letters:
        result = result * 26 + ord(letter) - ord("A") + 1
    return result - 1


def transform_eirgrid(source_id: str, source_path: Path, output_root: Path) -> dict:
    with zipfile.ZipFile(source_path) as workbook:
        wb = ET.fromstring(workbook.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in rels_xml}
        shared: list[str] = []
        if "xl/sharedStrings.xml" in workbook.namelist():
            ss = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
            shared = ["".join(n.text or "" for n in si.iter(f"{{{XLS_NS}}}t")) for si in ss.findall(f"{{{XLS_NS}}}si")]
        sheets = wb.findall(f".//{{{XLS_NS}}}sheet")
        sheet = next((s for s in sheets if s.attrib.get("name") == "System Data"), sheets[0])
        target = rels[sheet.attrib[f"{{{REL_NS}}}id"]]
        sheet_path = target if target.startswith("xl/") else f"xl/{target}"
        xml = ET.fromstring(workbook.read(sheet_path))
        xml_rows = xml.findall(f".//{{{XLS_NS}}}sheetData/{{{XLS_NS}}}row")
        header_cells = xml_rows[0].findall(f"{{{XLS_NS}}}c")
        last_col = max(_col_index(c.attrib["r"]) for c in header_cells)
        header = [""] * (last_col + 1)
        for cell in header_cells:
            header[_col_index(cell.attrib["r"])] = _cell_value(cell, shared).strip()
        # EirGrid appends a blank spacer and a contact note to the header row.
        if "" in header:
            header = header[: header.index("")]
        header = [name for name in header if not name.startswith("For queries relating")]
        if not header or header[0] != "DateTime":
            raise ValueError("EirGrid System Data header changed")
        fields = [re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") for name in header]
        fields[0] = "datetime_excel_serial"
        if len(set(fields)) != len(fields):
            raise ValueError("EirGrid workbook has duplicate normalized columns")
        rows: list[dict] = []
        rejected: list[dict] = []
        for xml_row in xml_rows[1:]:
            row = {field: "" for field in fields}
            for cell in xml_row.findall(f"{{{XLS_NS}}}c"):
                index = _col_index(cell.attrib["r"])
                if index < len(fields):
                    row[fields[index]] = _cell_value(cell, shared)
            try:
                if float(row["datetime_excel_serial"]) < 1:
                    raise ValueError
            except (TypeError, ValueError):
                rejected.append({**row, "reject_reason": "invalid_datetime_serial"})
                continue
            rows.append(row)
    return _finish(
        source_id,
        source_path,
        output_root,
        "eirgrid_system_data.csv",
        rows,
        rejected,
        ["datetime_excel_serial", "gmt_offset"],
        {
            "sheet_name": sheet.attrib.get("name"),
            "source_columns": header,
            "row_count_including_header": len(xml_rows),
            "timezone_status": "Excel DateTime serial and GMT Offset preserved; no UTC conversion inferred",
        },
    )


def _met_metadata(lines: list[str]) -> dict:
    data = {}
    for line in lines[:6]:
        if line.startswith("Station Name:"):
            data["station_name"] = line.split(":", 1)[1].strip()
        elif line.startswith("Station Height:"):
            data["station_height"] = line.split(":", 1)[1].strip()
        elif line.startswith("Latitude:"):
            match = re.search(r"Latitude:\s*([\d.]+).*Longitude:\s*([-\d.]+)", line)
            if match:
                data["latitude"], data["longitude"] = match.groups()
    return data


def transform_met(source_id: str, source_path: Path, output_root: Path) -> dict:
    lines = source_path.read_text(encoding="utf-8-sig").splitlines()
    metadata = _met_metadata(lines)
    descriptions = []
    for line in lines:
        if re.match(r"^\s*\d{1,2}-[A-Za-z]{3}-\d{4},", line):
            break
        match = re.match(r"^\s*([a-z0-9_]+(?:\s+[a-z0-9_]+)?)\s+-", line, re.I)
        if match:
            descriptions.append(re.sub(r"\s+", "_", match.group(1).lower()))
    header_line = next((line for line in lines if line.lower().startswith("date,")), None)
    if header_line:
        headers = next(csv.reader([header_line]))
        indicator_names = [name for name in descriptions if name.startswith("ind_")]
        if not indicator_names:
            indicator_names = [
                name for name in descriptions
                if name in {"imaxdy", "imindy", "irrd", "iffhm", "iddhm", "iffhg"}
            ]
        indicator_idx = 0
        fields = []
        for raw in headers:
            if raw.lower() == "ind" and indicator_idx < len(indicator_names):
                fields.append(indicator_names[indicator_idx])
                indicator_idx += 1
            else:
                fields.append(raw.strip().lower())
    else:
        fields = descriptions
    if not fields or fields[0] != "date":
        raise ValueError(f"Met Éireann columns changed in {source_path}")
    rows = []
    rejected = []
    for line in lines:
        if not re.match(r"^\s*\d{1,2}-[A-Za-z]{3}-\d{4},", line):
            continue
        values = next(csv.reader([line]))
        row = dict(metadata)
        if len(values) != len(fields):
            rejected.append({**row, "source_row": line, "reject_reason": "unexpected_column_count"})
            continue
        row.update(dict(zip(fields, values)))
        try:
            row["date"] = datetime.strptime(values[0].strip(), "%d-%b-%Y").date().isoformat()
        except ValueError:
            rejected.append({**row, "reject_reason": "invalid_date"})
            continue
        rows.append(row)
    return _finish(
        source_id,
        source_path,
        output_root,
        f"{source_id}.csv",
        rows,
        rejected,
        ["date"],
        {
            "station_metadata": metadata,
            "source_fields": fields,
            "timezone": "source daily record definition preserved; no UTC conversion",
        },
        prefer_completeness=True,
    )


def transform_all(raw_root: Path = Path("data/raw"), output_root: Path = Path("data/processed")) -> list[dict]:
    jobs: list[tuple[str, str, Callable]] = [
        ("cso_mec02", "cso_mec02/*/MEC02.json", transform_jsonstat),
        ("seai_sei01", "seai_sei01/*/SEI01.json", transform_jsonstat),
        ("eirgrid_system_data_qtr_hourly", "eirgrid_system_data_qtr_hourly/*/*.xlsx", transform_eirgrid),
        ("met_dublin_glasnevin", "met_dublin_glasnevin/*/dly1823.csv", transform_met),
        ("met_dublin_airport_daily", "met_dublin_airport_daily/*/dly532.csv", transform_met),
    ]
    return [transform(source_id, _latest(raw_root, pattern), output_root) for source_id, pattern, transform in jobs]
