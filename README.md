# Spatial Portal Search

A QGIS plugin that adds a dock panel for finding spatial data and dropping it
straight onto the map — no downloads, no format conversion.

## Two ways to add data

**Search Portal tab** — keyword search against an Esri ArcGIS Portal catalog
(the same API that powers the search box on portal.spatial.nsw.gov.au and
ArcGIS Online). Pick a preset portal or type a custom one, search a term like
"cadastre", then double-click a result (or select it and click **Add to Map**).

**Add by URL tab** — for services that aren't behind a portal you can search:
paste an ArcGIS REST (FeatureServer/MapServer/ImageServer), WMS, or WFS URL
directly, pick the type, and click **Add to Map**.

A **Format** dropdown on the Search Portal tab lets you filter results to a
single type (Feature Service, Map Service, Vector Tile Service, WMS, WFS, Web
Map, CSV, etc.) instead of scanning through everything.

## Supported result types

| Type | Added as |
|---|---|
| Feature Service / Feature Layer / Table | Vector layer |
| Map Service / Image Service | Raster layer |
| Vector Tile Service | Styled vector tiles (real cartographic style + icons, not a generic default) |
| WMS | Raster layer, you'll be asked which sub-layer if there's more than one |
| WFS | Vector layer, same sub-layer picker |
| Web Map | Resolves its basemap + operational layers, lets you pick one to add |
| Web Mapping Application | Resolves to its underlying web map, then same as above |
| GeoJSON / KML | Loaded directly |
| CSV | Downloaded, auto-detects latitude/longitude columns |
| Shapefile / File Geodatabase | Downloaded zip, loaded without manual extraction |

Scene (3D) services aren't supported. Other result types (documents,
dashboards, StoryMaps, etc.) don't have anything QGIS can render, so they're
skipped with a message pointing you to the item's own page instead.

## Installing

**From the QGIS plugin repository (recommended):** in QGIS open
**Plugins → Manage and Install Plugins → All**, search for
"Spatial Portal Search" and click **Install Plugin**.

**From a zip:** download the release zip, then in QGIS use
**Plugins → Manage and Install Plugins → Install from ZIP**. The top level of
the zip must be the `nsw_spatial_search` folder (the one containing
`metadata.txt`).

After installing, click the toolbar icon (or **Plugins → Spatial Portal
Search**) to open the dock.

Requirements: QGIS 3.22 or later (QGIS 4 supported). No extra Python packages.

## Notes

- Only public portal content is searched — there's no login/authentication.
- Network requests use QGIS's own network stack, so your QGIS proxy/auth
  settings apply.

## Feedback and bugs

Please report problems or ideas on the issue tracker:
https://github.com/hmosalmannejad-cyber/nsw_spatial_search/issues

## Data and terms of use

The plugin only connects QGIS to services that are already public. Each dataset
keeps its own licence and terms of use (NSW Spatial Services data is mostly
CC BY 4.0). Check the item's page on the portal before reusing the data, and
attribute the data owner.

## License

Copyright (C) 2026 Hamid M.

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 2 of the License, or (at your option) any later
version. See `LICENSE` for the full text.

## Building a release (maintainers)

The plugin code lives in `nsw_spatial_search/`. To make the zip for
plugins.qgis.org:

```
python make_release.py
```

This checks `metadata.txt` against the repository rules and writes
`dist/nsw_spatial_search-<version>.zip` (without `__pycache__` or other
generated files). Raise `version` in `metadata.txt` and add a `changelog` line
before every upload, because the repository rejects a version number it has
already seen.
