# Live check

`node tests/live_check.mjs` loads the published site the way a visitor's browser does and checks that, at every
place in `incidents.json`, the map shows that kind of water (pool, pond, canal) within the listed radius. It also
checks that the page and its scripts load. It runs every morning and after every deploy
(`.github/workflows/live-check.yml`); a failure opens an issue labelled `live-check`.

`incidents.json` holds places in Florida where a child drowned, located from local news reports at block,
intersection or complex level. Locations only: no names, ages, dates or links, and these points are never shown on
the site. Block-level means the check confirms the map shows that kind of water on that block, not in one yard.

Run it before publishing too: `node tests/live_check.mjs` (live) or point it at a preview with a base URL.
To add a place: append an entry with the water type and a radius (pool 150 m, pond 300 m, canal 200 m; +100 m when
only the street is known).
