#!/usr/bin/env python3
"""Build a self-contained HTML map and a geographic join audit."""

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import unicodedata


ASSETS = Path(__file__).resolve().parents[1] / "assets"
DEMOS = ("world", "us-counties", "brazil-municipalities")
NUMBER = re.compile(
    r"[+-]?(?P<significand>[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
)
REVIEW_COLUMNS = ("row_number", "key", "raw_value", "status", "feature_id", "method", "detail")


def unique_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"repeated JSON object member {key!r}")
        result[key] = value
    return result


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_members)
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc


def identifier(value, context):
    if (isinstance(value, str) and value.strip()) or type(value) is int:
        return str(value).strip()
    raise ValueError(f"{context} needs a non-empty string or integer identifier")


def position_is_valid(position):
    if not isinstance(position, list) or len(position) < 2:
        return False
    if not all(type(value) in (int, float) for value in position):
        return False
    lon, lat, *extra = position
    return -180 <= lon <= 180 and -90 <= lat <= 90 and all(
        type(value) is int or math.isfinite(value) for value in extra
    )


def polygon_is_valid(polygon):
    if not isinstance(polygon, list) or not polygon:
        return False
    return all(
        isinstance(ring, list)
        and len(ring) >= 4
        and ring[0] == ring[-1]
        and all(position_is_valid(position) for position in ring)
        and len({(position[0], position[1]) for position in ring}) >= 3
        for ring in polygon
    )


def read_features(path, geo_key, label_property):
    document = read_json(path)
    if not isinstance(document, dict) or document.get("type") != "FeatureCollection":
        raise ValueError(f"{path.name}: expected a GeoJSON FeatureCollection")
    items = document.get("features")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{path.name}: FeatureCollection needs at least one feature")

    features = []
    for index, item in enumerate(items, start=1):
        context = f"{path.name} feature {index}"
        if not isinstance(item, dict) or item.get("type") != "Feature":
            raise ValueError(f"{context}: expected a GeoJSON Feature")
        properties = item.get("properties")
        if not isinstance(properties, dict):
            raise ValueError(f"{context}: missing feature properties")
        code = identifier(properties.get(geo_key), f"{context} property {geo_key!r}")
        label = properties.get(label_property)
        if label_property not in properties or (label is not None and type(label) not in (str, int)):
            raise ValueError(f"{context} property {label_property!r} must be a label or null")
        label = str(label).strip() if label is not None else ""
        geometry = item.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError(f"{context}: only Polygon and MultiPolygon geometry is supported")
        coordinates = geometry.get("coordinates")
        polygons = [coordinates] if geometry["type"] == "Polygon" else coordinates
        if not isinstance(polygons, list) or not polygons or not all(
            polygon_is_valid(polygon) for polygon in polygons
        ):
            raise ValueError(
                f"{context}: polygon rings must be closed, with valid coordinates and at least "
                "three distinct longitude/latitude pairs"
            )
        features.append({
            "id": code, "label": label or code, "match": None,
            "geometry": {"type": geometry["type"], "coordinates": coordinates},
        })
    return features


def csv_rows(path, key_column, value_column):
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        try:
            headers = next(reader, [])
            if len(headers) != len(set(headers)):
                raise ValueError(f"{path.name}: CSV headers must be unique")
            for column in (key_column, value_column):
                if column not in headers:
                    raise ValueError(f"{path.name}: missing CSV column {column!r}")
            key_index, value_index = headers.index(key_column), headers.index(value_column)
            while True:
                line = reader.line_num + 1
                cells = next(reader, None)
                if cells is None:
                    return
                if not cells:
                    continue
                if len(cells) != len(headers):
                    raise ValueError(f"{path.name}: row {line} has {len(cells)} fields, expected {len(headers)}")
                yield line, cells[key_index], cells[value_index]
        except csv.Error as exc:
            raise ValueError(f"{path.name}: malformed CSV near line {reader.line_num}: {exc}") from exc


def read_aliases(path, by_id):
    if not path:
        return {}
    raw = read_json(path)
    if not isinstance(raw, dict):
        raise ValueError(f"{path.name}: aliases must be a JSON object mapping input keys to feature IDs")
    aliases = {}
    for key, value in raw.items():
        key = identifier(key, f"{path.name} alias key")
        target = identifier(value, f"{path.name} alias target for {key!r}")
        if key in aliases:
            raise ValueError(f"{path.name}: repeated alias {key!r}")
        if target not in by_id:
            raise ValueError(f"{path.name}: alias {key!r} targets unknown feature ID {target!r}")
        if key in by_id and key != target:
            raise ValueError(f"{path.name}: alias {key!r} conflicts with an exact feature ID")
        aliases[key] = target
    return aliases


def name_key(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def digits_only(value):
    return value.isascii() and value.isdigit()


def number_value(raw):
    token = raw.strip()
    numeric = NUMBER.fullmatch(token)
    if numeric is None:
        return None
    value = float(token)
    if not math.isfinite(value):
        return None
    if value == 0 and any(char in "123456789" for char in numeric["significand"]):
        return None
    return value


def candidates_text(candidates):
    return ", ".join(sorted(set(candidates)))


def unresolved_key(key, labels, digits):
    candidates = labels.get(name_key(key), ())
    if len(candidates) > 1:
        return "ambiguous", f"Name matches multiple features: {candidates_text(candidates)}. Use a feature ID."
    if candidates:
        return "unmatched", f"Name suggests feature {candidates[0]}. Confirm it with an explicit alias or use its ID."
    if digits_only(key):
        possibilities = digits.get(key.lstrip("0"), ())
        if possibilities:
            return "unmatched", (
                f"Possible ID formatting mismatch: {candidates_text(possibilities)}. "
                "Check for missing or extra leading zeros."
            )
    return "unmatched", "No exact feature ID or confirmed alias."


def match_rows(input_rows, features, aliases_path):
    by_id, labels, digits = defaultdict(list), defaultdict(list), defaultdict(list)
    for feature in features:
        code = feature["id"]
        by_id[code].append(feature)
        labels[name_key(feature["label"])].append(code)
        if digits_only(code):
            digits[code.lstrip("0")].append(code)

    aliases = read_aliases(aliases_path, by_id)
    rows, claims = [], defaultdict(list)
    for line, raw_key, raw_value in input_rows:
        key = raw_key.strip()
        value = number_value(raw_value)
        row = dict(row_number=line, key=raw_key, raw_value=raw_value, status=None,
                   feature_id=None, method=None, detail="")
        rows.append(row)
        if not key:
            row.update(status="missing_key", detail="The CSV identifier is empty.")
            continue

        target = key if key in by_id else aliases.get(key)
        if target:
            row.update(feature_id=target, method="exact" if key in by_id else "alias")
        if value is None:
            row.update(status="invalid_value", detail="Expected a finite decimal within the supported numeric range.")
        if target and len(by_id[target]) == 1:
            claims[target].append((row, value))
            continue
        if target:
            status, detail = "ambiguous", f"Boundary ID {target!r} occurs multiple times."
        else:
            status, detail = unresolved_key(key, labels, digits)
        if row["status"] is None:
            row.update(status=status, detail=detail)
        else:
            row["detail"] += f" {detail}"

    for target, matches in claims.items():
        if len(matches) > 1:
            line_numbers = ", ".join(str(row["row_number"]) for row, _ in matches)
            for row, _ in matches:
                detail = f"CSV rows {line_numbers} claim the same feature ID {target!r}."
                if row["status"] == "invalid_value":
                    row["detail"] += f" {detail}"
                else:
                    row.update(status="duplicate", detail=detail)
        else:
            row, value = matches[0]
            if row["status"] is None:
                row.update(status="matched")
                by_id[target][0]["match"] = {
                    "row_number": row["row_number"], "key": row["key"], "value": value,
                    "raw_value": row["raw_value"], "method": row["method"],
                }
    return rows


def spreadsheet_cell(value):
    if isinstance(value, str) and value and (
        value.startswith(("\r", "\n", "\t"))
        or value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
    ):
        return "'" + value
    return value


def write_outputs(out_dir, payload):
    if out_dir.is_symlink() or (out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir()))):
        raise ValueError(f"output directory must be new or empty: {out_dir}")
    template = (ASSETS / "map-template.html").read_text(encoding="utf-8")
    marker = "__MAP_PAYLOAD__"
    if template.count(marker) != 1:
        raise ValueError("the map template must contain one payload placeholder")

    # The payload is embedded in an HTML script element, including untrusted CSV text.
    embedded = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    embedded = embedded.replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")
    report = {
        **payload,
        "features": [
            {"id": feature["id"], "label": feature["label"], "match": feature["match"]}
            for feature in payload["features"]
        ],
    }

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".map-open-data-", dir=out_dir.parent) as temp:
        bundle = Path(temp) / "bundle"
        bundle.mkdir()
        (bundle / "map.html").write_text(template.replace(marker, embedded), encoding="utf-8")
        (bundle / "report.json").write_text(
            json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2) + "\n",
            encoding="utf-8",
        )
        with (bundle / "review.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=REVIEW_COLUMNS)
            writer.writeheader()
            writer.writerows(
                {field: spreadsheet_cell(row[field]) for field in REVIEW_COLUMNS}
                for row in payload["rows"] if row["status"] != "matched"
            )
        bundle.replace(out_dir)


def run_build(args):
    features = read_features(args.geojson, args.geo_key, args.label_property)
    rows = match_rows(csv_rows(args.csv, args.csv_key, args.value_column), features, args.aliases)
    matched = sum(row["status"] == "matched" for row in rows)
    counts = {
        "input_rows": len(rows),
        "matched_rows": matched,
        "review_rows": len(rows) - matched,
        "total_features": len(features),
        "unmatched_features": len(features) - matched,
    }
    write_outputs(args.out_dir, {
        "title": args.title or f"Map of {args.value_column}",
        "source": args.source or args.csv.name,
        "boundary_source": args.boundary_source or args.geojson.name,
        "value_column": args.value_column,
        "features": features,
        "rows": rows,
        "counts": counts,
    })
    print(f"{matched} matched, {counts['review_rows']} review, "
          f"{counts['unmatched_features']} boundaries without data.")
    for name in ("map.html", "report.json", "review.csv"):
        print(args.out_dir / name)


def run_demo(args):
    directory = ASSETS / "examples" / args.example
    config = read_json(directory / "config.json")
    aliases = config.get("aliases")
    run_build(argparse.Namespace(
        csv=directory / config["csv"], geojson=directory / config["geojson"],
        csv_key=config["csv_key"], geo_key=config["geo_key"], value_column=config["value_column"],
        label_property=config["label_property"], title=config["title"], source=config["source"],
        boundary_source=config["boundary_source"], aliases=directory / aliases if aliases else None,
        out_dir=args.out_dir,
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    build = subcommands.add_parser("build", help="join a CSV to local GeoJSON boundaries")
    build.add_argument("--csv", type=Path, required=True)
    build.add_argument("--geojson", type=Path, required=True)
    build.add_argument("--csv-key", required=True, help="geographic ID column in the CSV")
    build.add_argument("--geo-key", required=True, help="geographic ID property in GeoJSON")
    build.add_argument("--value-column", required=True)
    build.add_argument("--label-property", required=True, help="name property in GeoJSON")
    build.add_argument("--aliases", type=Path, help="JSON object of user-confirmed ID mappings")
    build.add_argument("--title")
    build.add_argument("--source", help="CSV attribution text or URL")
    build.add_argument("--boundary-source", help="boundary attribution text or URL")
    build.add_argument("--out-dir", type=Path, required=True, help="new or empty output directory")
    build.set_defaults(handler=run_build)

    demo = subcommands.add_parser("demo", help="run a bundled example offline")
    demo.add_argument("example", choices=DEMOS)
    demo.add_argument("--out-dir", type=Path, required=True, help="new or empty output directory")
    demo.set_defaults(handler=run_demo)

    args = parser.parse_args()
    try:
        args.handler(args)
    except (OSError, ValueError) as exc:
        print(f"map-open-data: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
