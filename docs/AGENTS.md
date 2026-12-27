# metafood Agent Directives

Agents modifying metafood MUST enforce these project-specific invariants:

- **Flat PEP 420 Namespace & 1:1 Test Parity:** Keep mxy.food as a bounded
  flat package (<= 10 modules including PackageExports __init__.py) under
  food/lib/python/mxy/food/ containing Paths, LogParser,
  FoodAliasCatalog, NutrientCalculator, DriEvaluator, BandChartRenderer,
  MetafoodServer, and MetafoodCli, mirrored 1:1 by Test*.py suites under
  food/tests/python/mxy/food/. Never place __init__.py in lib/,
  lib/python/, wmc/, tests/, tests/python/, or tests/python/mxy/.
- **Strict Cross-Project Isolation:** Import only Python stdlib and mxy.core
  across project boundaries. Never import mxy.qs or any other sibling project
  inside metafood/. Bridge nutrition data to mxy.qs.streams.food strictly via
  versioned JSONL export files under food/data/exports/.
- **Port 7712 BorgWebServer Composition:** Bind MetafoodServer to default
  loopback port 7712 by composing mxy.core.web.BorgWebServer without editing
  the frozen BorgWebServer monolith. Delegate /healthz, /statusz, /artifactz,
  /actionz, and static web/ assets to self.borg while routing read-only /api/*
  nutrition JSON and inline SVG endpoints through MetafoodServer.
- **Option 1B, Single-SUT Tests, & Safe Assertions:** food/project.json
  enables module_imports, option_1b, and single_sut_tests on port 7712. Keep
  newly authored classes <= 650 lines (<= 12 public methods) and methods <= 65
  lines (110-line verifier ceiling) with 1-line docstrings. Reference siblings
  via relative imports and external packages via module-only imports. Use
  tempfile.TemporaryDirectory with Path(tmp).resolve(), bind_and_activate=False
  for HTTP server tests, and bounded assertTrue substring checks on HTML/SVG.
- **Zero-CWD Paths, Atomic Writes, & Zero-CDN Rendering:** Resolve all paths
  through mxy.food.Paths without Path.cwd(). Write exports, charts, and
  staged portal artifacts atomically via mxy.core.workspace.AtomicFileWriter.
  Keep all SVG corridor charts, HTML dashboards, and food/web/index.html
  100% zero-CDN with strict html.escape sanitization and <= 80-column CLI
  tables via mxy.core.log.TextTable.
- **Zero-Variable Makefile & Doc Hygiene:** Keep food/Makefile targets
  zero-variable (parse, report, charts, export-qs, catalog, catalog-%,
  stage-web, serve, serve-local). Wrap food/docs/*.md at <= 80 columns with
  zero inline backticks and zero em-dashes.
- **Tracked vs. Gitignored Hygiene:** Track food/project.json, .gitignore,
  Makefile, bin/food.py, data/catalog/usda_branded_catalog.json,
  data/catalog/dri_bounds.json, data/fixtures/sample_2026.log, lib/, tests/,
  web/index.html, and docs/. Keep personal logs (data/logs/), QS exports
  (data/exports/), rendered charts (data/charts/), staged bundles
  (data/portal_bundle/), and local catalog overrides
  (data/catalog/local_override.json) gitignored.
