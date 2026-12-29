---
name: map-open-data
description: Build an interactive, source-traceable choropleth from a local CSV and GeoJSON polygons, or run the bundled world, U.S. county, and Brazil municipality demos. Use when mapping data by country, state, county, or municipality and reporting unmatched rows or ambiguous geographic identifiers.
---

# Map open data

Use Python 3.10+ and the bundled script for the geographic join and the HTML. Resolve its path relative to this skill directory. Read the resulting `report.json` before describing a result or claiming that a row mapped.

## Run a demo

```bash
python3 <skill-dir>/scripts/map_open_data.py demo world --out-dir ./map-output
```

The other demo names are `us-counties` and `brazil-municipalities`. Use a new or empty output directory. The numbers used for coloring these demos are synthetic. The boundaries and geographic identifiers are sourced from public datasets, described in [demo sources](assets/examples/SOURCES.md).

## Map the user's data

1. Inspect the CSV headers, a few sample rows, and the GeoJSON properties. Confirm that the CSV and boundaries describe the same geographic level and, when applicable, the same time period. Inspect geographic IDs as text so leading zeros and accents are preserved.
2. Select a shared identifier and a numeric measure. Prefer official codes. If the files have no common ID, use an explicit alias file only for matches supported by the inputs, the user, or an authoritative crosswalk. An alias file is a JSON object mapping a CSV key to a GeoJSON key. Leave uncertain matches in review and explain what would resolve them.
3. Generate the map with the script. Supply a title, value source, and boundary source when available. Scope the run to the user's files and intended output directory.

```bash
python3 <skill-dir>/scripts/map_open_data.py build \
  --csv values.csv --geojson regions.geojson \
  --csv-key region_id --geo-key region_id --label-property name \
  --value-column population --title "Population by region" \
  --source "Population data publisher and date" \
  --boundary-source "Boundary publisher and edition" \
  --out-dir ./map-output
```

Add `--aliases approved-aliases.json` when needed. The script accepts polygon and multipolygon GeoJSON. To change the input assumptions, confirm the corrected geography or identifiers and rerun into a new output directory.

## Report the result

Link to `map.html`, `report.json`, and `review.csv`. Give the number of mapped rows and rows needing review, and identify each consequential issue using the CSV row or key. An unmapped boundary has no measured value in the output, while a matched numeric zero is a value. The HTML embeds the data and works without a map server, tile service, or API key. Treat the HTML and reports as copies of the input data when sharing them.
