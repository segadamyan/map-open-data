# Demo data

The three demos pair real geographic boundaries with synthetic counts. Each `values.csv` is a small fixture committed alongside its map input. The counts do not represent populations, survey results, or other measurements.

| Demo | Expected rows | Review case |
| --- | --- | --- |
| World | 12 matched, 1 for review | `XXX` has no feature. Argentina's zero remains a mapped value. |
| U.S. counties | 5 matched, 1 for review | `1047` is missing the leading zero from Dallas County's `01047`. |
| Brazil municipalities | 5 matched, 2 for review | The explicit alias maps `Sao Paulo` to `3550308`. `Osasco` is a name-only candidate, and `Future Municipality` is an unmatched fixture. |

## World

Made with Natural Earth, version 5.1.2, 1:110m Admin 0 Countries. The fixture keeps the source geometries at six decimal places and prunes properties. Its `country_code` is Natural Earth's `ISO_A3_EH` when available. The three boundary features without an ISO code receive a local key prefixed with `NE-` based on `ADM0_A3`. The shape conventions follow the source vintage.

[Source GeoJSON](https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_110m_admin_0_countries.geojson) · [Natural Earth public domain terms](https://www.naturalearthdata.com/about/terms-of-use/)

## U.S. counties

U.S. Census Bureau, 2024 Cartographic Boundary Files, county layer, 1:500,000. The six features cover part of central Alabama. The fixture converts the selected shapefile features to GeoJSON, keeps `GEOID` as a string and `NAMELSAD` as the display name, and rounds coordinates to four decimal places. The source archive metadata permits reuse with acknowledgment to the U.S. Census Bureau and specifies use for small-scale visual display.

[Census boundary files](https://www.census.gov/geographies/mapping-files/2024/geo/carto-boundary-file.html) · [Source shapefile archive and metadata](https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_county_500k.zip)

## Brazil municipalities

Source and attribution — Instituto Brasileiro de Geografia e Estatística (IBGE), `Malha Municipal Digital 2023`, São Paulo. The fixture keeps six municipalities in greater São Paulo. It converts the selected shapefile features to GeoJSON, retains `CD_MUN` and `NM_MUN`, simplifies geometry at a 0.001° tolerance, and rounds coordinates to four decimal places. IBGE makes the source and derived data available under terms compatible with CC BY 4.0, with credit required.

[IBGE source shapefile archive](https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2023/UFs/SP/SP_Municipios_2023.zip) · [IBGE municipal codes](https://www.ibge.gov.br/explica/codigos-dos-municipios.php) · [IBGE technical and legal notes](https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102152.pdf#page=10) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
