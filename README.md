# Map Open Data

**Turn a CSV and GeoJSON into an interactive choropleth you can audit.** Map Open Data is an installable Agent Skill for Codex. Select a country, county, or municipality to see the input row behind its value. Open the review table to see which records could not be matched.

[Live demos](https://segadamyan.github.io/map-open-data/) · [Install in Codex](#install-in-codex) · [Use your own data](#map-your-data) · [Data sources](skills/map-open-data/assets/examples/SOURCES.md)

[![World map preview showing Argentina’s recorded zero and the unknown country code XXX in review](site/media/map-open-data.png)](https://segadamyan.github.io/map-open-data/world/map.html)

## Try it

| Demo | What to look for |
| --- | --- |
| [World](https://segadamyan.github.io/map-open-data/world/map.html) | Argentina has a recorded zero. The unknown country code `XXX` is in review. |
| [U.S. counties](https://segadamyan.github.io/map-open-data/us-counties/map.html) | Five counties map. The input `1047` is flagged with `01047` as a candidate. |
| [Brazil municipalities](https://segadamyan.github.io/map-open-data/brazil-municipalities/map.html) | An approved alias maps `Sao Paulo` to `3550308`. `Osasco` and `Future Municipality` remain in review. |

The demos have real geographic boundaries and synthetic values. Click a region on the map or select it from the keyboard-accessible region list.

## Install in Codex

Run the [Skills CLI](https://github.com/vercel-labs/skills) from the workspace where you want the skill.

```bash
npx skills add segadamyan/map-open-data --skill map-open-data --agent codex
```

The installer uses Node.js. Generating a map requires Python 3.10+, and you can open the result in a browser.

Try this prompt in a new Codex session in that workspace.

> Use $map-open-data to run the U.S. county demo. Open the report and tell me what happened to the county code that lost its leading zero.

<details>
<summary>Install a pinned release with Git</summary>

For a first install in this workspace:

```bash
git clone --branch v0.1.0 --depth 1 https://github.com/segadamyan/map-open-data.git map-open-data-src
mkdir -p .agents/skills
cp -R map-open-data-src/skills/map-open-data .agents/skills/
```

</details>

You can also run the script directly.

```bash
python3 .agents/skills/map-open-data/scripts/map_open_data.py demo us-counties --out-dir ./map-output
```

## Map your data

Use a UTF-8 CSV and a GeoJSON FeatureCollection with Polygon or MultiPolygon regions. Join on geographic IDs whenever both inputs provide them. Explicit aliases can bridge known differences. Duplicate claims, name-only suggestions, and unknown identifiers remain in review.

```bash
python3 .agents/skills/map-open-data/scripts/map_open_data.py build \
  --csv values.csv --geojson regions.geojson \
  --csv-key region_id --geo-key region_id --label-property name \
  --value-column population --title "Population by region" \
  --out-dir ./map-output
```

Point `--out-dir` at a new or empty directory. Use `--source` and `--boundary-source` to label the inputs, and `--aliases` to provide a JSON object mapping input keys to confirmed geographic IDs.

- `map.html` embeds the map, input values, source row references, and review table. It opens offline.
- `report.json` records each row's outcome, the match method, and totals.
- `review.csv` lists the rows that need a decision.

## Verification

Run the local tests with `python3 -m unittest discover -s tests -v`. GitHub Actions runs them on Python 3.10 and 3.14. [Test workflow](https://github.com/segadamyan/map-open-data/actions/workflows/test.yml)

All three demos also ran in separate, fresh Codex CLI sessions with the skill installed in the workspace. Each session read `SKILL.md`, ran the bundled command, and inspected the generated report. The resulting artifacts confirmed these counts.

| Codex run | Mapped | Review |
| --- | ---: | ---: |
| World | 12 | 1 |
| U.S. counties | 5 | 1 |
| Brazil municipalities | 5 | 2 |

## Feedback

Have a public dataset that is tricky to map? Share the source, geography level, and join field in an issue so the case can be reproduced. [Open an issue](https://github.com/segadamyan/map-open-data/issues/new/choose)

The code is under [MIT](LICENSE). The bundled geographic datasets retain their [original attribution and terms](skills/map-open-data/assets/examples/SOURCES.md).
