# MetaFood Architectural Decisions

## D1. Flat Sibling Project vs. Nested QS Module

- **Decision:** Bootstrap metafood/ as a standalone flat sibling project on
  port 7712 communicating with wmc.qs.streams.food solely through versioned
  JSONL exports.
- **Why Chosen:** Preserves the workspace flat-sibling law, keeps nutrition
  domain modeling, catalog management, and SVG rendering independent of QS
  Takeout pipelines, and enables standalone local portal operation.
- **Evaluated Options and Why Rejected:** Embedding the parser, catalog, and
  DRI chart engine inside qs/lib/python/wmc/qs/streams/food/ was rejected
  because it would bloat qs subpackages beyond the 10-file ceiling and couple
  nutrition UI serving to QS port 7704.

## D2. Tracked Seed JSON Catalog with Local Override vs. Live API or SQLite

- **Decision:** Store Tier-1 USDA reference foods, Tier-2 branded aliases, and
  composite recipes in tracked usda_branded_catalog.json merged at load time
  with optional gitignored local_override.json.
- **Why Chosen:** Guarantees 100% offline deterministic calculation, zero
  network latency or API key dependencies, human-readable Git diffs, and simple
  personal brand extensions without polluting tracked fixtures.
- **Evaluated Options and Why Rejected:** Live USDA FoodData Central HTTP
  lookups during parsing were rejected due to offline camping reliability
  requirements and nondeterministic test execution. A binary SQLite database
  was rejected for Day-1 MVP because plain JSON is directly inspectable and
  trivial to validate.

## D3. Pure Inline SVG Band Charts vs. Browser Chart Libraries

- **Decision:** Generate multi-month horizontal DRI corridor charts in Python
  via BandChartRenderer as pure inline SVG embedded in standalone HTML.
- **Why Chosen:** Satisfies the zero-CDN invariant, renders identically offline
  in static files and via /api/charts/NUTRIENT.svg, and remains directly
  verifiable in deterministic Python unit tests.
- **Evaluated Options and Why Rejected:** External JS charting libraries
  (Chart.js, Plotly, D3) were rejected because CDN imports violate zero-CDN
  policy and vendoring multi-hundred-KB JS bundles adds unnecessary maintenance.

## D4. BorgWebServer Composition vs. Modifying Frozen Monolith

- **Decision:** Compose wmc.common.web.BorgWebServer inside MetafoodServer on
  default port 7712, routing /api/* locally and delegating Borg endpoints and
  static web assets to self.borg.
- **Why Chosen:** Respects the zero-net-growth ratchet on the 850-line
  BorgWebServer monolith while inheriting RBAC artifact streaming, /healthz,
  /statusz, /actionz, and CORS handling unchanged.
- **Evaluated Options and Why Rejected:** Subclassing or patching
  BorgWebServer.py directly was rejected due to the frozen monolith ratchet.
