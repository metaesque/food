# food Project Interface Index

Auto-generated on 2026-12-27 12:16:49. Attach alongside CLI scripts or WORKSPACE_INTERFACE.md
so AI collaborators can pinpoint exact class files before requesting source.

## 1. CLI Entrypoints (bin/)

- See food/docs/CLI.md and WORKSPACE_CLI.md for CLI flags, subcommands, and Make targets.
- Entrypoints (1): food.py

## 2. Python Library Classes (lib/python/mxy/)

### food/lib/python/mxy/food/BandChartRenderer.py (497 lines, 17,305 bytes | Test: OK (food/tests/python/mxy/food/TestBandChartRenderer.py))

- Summary: Zero-CDN inline SVG horizontal DRI corridor and HTML dashboard renderer.
- WMC Imports: mxy.core (workspace)
- Class BandChartRenderer - Renders standalone multi-month DRI min/max corridor SVG and HTML.
  - renderSvg(cls, nutrient: str, series: Mapping[str, Any], *, width: int = 720, height: int = 210) -> str - Render one standalone zero-CDN inline SVG DRI corridor chart.
  - renderDashboard(cls, dri_report: Mapping[str, Any], *, nutrients: Optional[Sequence[str]] = None, title: str = 'MetaFood DRI Corridor Dashboard') -> str - Render a standalone zero-CDN multi-month HTML corridor dashboard.
  - writeCharts(cls, dri_report: Mapping[str, Any], out_dir: str | Path, *, nutrients: Optional[Sequence[str]] = None, title: str = 'MetaFood DRI Corridor Dashboard') -> Dict[str, Any] - Atomically write per-nutrient SVG files and index.html dashboard.

### food/lib/python/mxy/food/DriEvaluator.py (252 lines, 9,423 bytes | Test: OK (food/tests/python/mxy/food/TestDriEvaluator.py))

- Summary: Age and sex Dietary Reference Intake (DRI) corridor evaluator.
- Class DriEvaluator - Evaluates daily nutrient totals against National Academies DRI bounds.
  - __init__(self, bounds_path: Optional[str | Path] = None, paths: Optional[Paths] = None, *, raw_data: Optional[Mapping[str, Any]] = None) -> None - Load tracked dri_bounds.json or an explicit in-memory bounds map.
  - normSex(cls, sex: str) -> str - Normalize sex selector to canonical M or F code.
  - ageBand(cls, age: int) -> str - Map adult numeric age into National Academies DRI age bracket.
  - nutrientUnit(self, nutrient: str) -> str - Return display unit string for one nutrient key.
  - profileBounds(self, age: Optional[int] = None, sex: Optional[str] = None) -> Dict[str, Dict[str, Optional[float]]] - Return min/max DRI bounds dict for the requested age and sex.
  - classify(cls, value: float, low: Optional[float], high: Optional[float]) -> str - Classify value against optional min/max DRI corridor bounds.
  - evalDay(self, day: Mapping[str, Any], *, age: Optional[int] = None, sex: Optional[str] = None) -> Dict[str, Any] - Evaluate one evaluated day's totals against age/sex DRI bounds.
  - evalSeries(self, source: Union[Mapping[str, Any], Sequence[Mapping[str, Any]]], *, age: Optional[int] = None, sex: Optional[str] = None, window: int = DEFAULT_WINDOW) -> Dict[str, Any] - Evaluate multi-day series with rolling averages and compliance.

### food/lib/python/mxy/food/FoodAliasCatalog.py (250 lines, 9,883 bytes | Test: OK (food/tests/python/mxy/food/TestFoodAliasCatalog.py))

- Summary: Two-tier USDA FoodData Central, branded alias, and recipe catalog.
- Class FoodAliasCatalog - Resolves Tier-1 USDA foods, Tier-2 branded aliases, and recipes.
  - __init__(self, catalog_path: Optional[str | Path] = None, override_path: Optional[str | Path] = None, paths: Optional[Paths] = None, *, raw_data: Optional[Mapping[str, Any]] = None, override_data: Optional[Mapping[str, Any]] = None) -> None - Load seed USDA/branded JSON and optional local overlay merge.
  - fromDict(cls, data: Mapping[str, Any], override: Optional[Mapping[str, Any]] = None) -> 'FoodAliasCatalog' - Build an in-memory FoodAliasCatalog directly from dicts.
  - nutrientKeys(self) -> Tuple[str, ...] - Return ordered nutrient field keys tracked by this catalog.
  - nutrientUnits(self) -> Dict[str, str] - Return shallow copy mapping nutrient key to display unit.
  - resolveFood(self, raw_slug: str) -> Optional[Dict[str, Any]] - Resolve a branded alias or Tier-1 USDA food into per-100g specs.
  - resolveRecipe(self, raw_slug: str) -> Optional[Dict[str, Any]] - Resolve a composite recipe slug into normalized ingredient items.
  - resolveAny(self, raw_slug: str) -> Optional[Dict[str, Any]] - Resolve slug as a composite recipe first, else branded/USDA food.
  - search(self, query: str = '', limit: int = 25) -> List[Dict[str, Any]] - Search USDA foods, branded aliases, and recipes by substring.
  - summary(self) -> Dict[str, Any] - Return catalog inventory counts and active override status.

### food/lib/python/mxy/food/LogParser.py (352 lines, 12,294 bytes | Test: OK (food/tests/python/mxy/food/TestLogParser.py))

- Summary: Line-oriented Meta-DSL parser for 2026.log nutrition files.
- Class LogParser - Parses 2026.log day, meal, food, metadata, and ingredient syntax.
  - normSlug(cls, raw: str) -> str - Normalize a raw food or meal label to lowercase snake_case.
  - normUnit(cls, raw_unit: Optional[str]) -> str - Normalize unit abbreviations to canonical lowercase unit keys.
  - toGrams(cls, amount: float, unit: str, unit_map: Optional[Mapping[str, float]] = None) -> Optional[float] - Convert amount and unit to grams using catalog overrides or SI.
  - extractMeta(cls, raw_line: str) -> Dict[str, Any] - Extract inline #: note, % HH:MM time, and @ location from text.
  - parseIngredient(cls, raw_token: str) -> Dict[str, Any] - Parse one ingredient token with +, -, % modifiers and unit fallback.
  - parseText(cls, text: str, source: str = '') -> Dict[str, Any] - Parse 2026.log Meta-DSL text into structured days, meals, and foods.
  - parseFile(cls, path: str | Path) -> Dict[str, Any] - Read UTF-8 2026.log file from disk and parse into structured days.

### food/lib/python/mxy/food/MetafoodCli.py (395 lines, 15,644 bytes | Test: OK (food/tests/python/mxy/food/TestMetafoodCli.py))

- Summary: Zero-CWD command-line interface for MetaFood parsing, DRI, charts, and web.
- WMC Imports: mxy.core (log)
- Class MetafoodCli - Implements parse, report, charts, export-qs, catalog, stage-web, serve.
  - buildParser(cls) -> argparse.ArgumentParser - Build the root metafood CLI argument parser and subcommands.
  - runParse(cls, paths: Paths, args: argparse.Namespace) -> int - Parse a 2026.log file and emit summary metrics or JSON.
  - runReport(cls, paths: Paths, args: argparse.Namespace) -> int - Evaluate log nutrients against age/sex DRI bounds and print table.
  - runCharts(cls, paths: Paths, args: argparse.Namespace) -> int - Render zero-CDN SVG and HTML DRI corridor charts to disk.
  - runExport(cls, paths: Paths, args: argparse.Namespace) -> int - Export evaluated meal and day records to QS-compatible JSONL.
  - runCatalog(cls, paths: Paths, args: argparse.Namespace) -> int - Search two-tier USDA, branded alias, and recipe catalog entries.
  - runStage(cls, paths: Paths, args: argparse.Namespace) -> int - Stage zero-CDN DRI dashboard artifacts into portal_bundle.
  - runServe(cls, paths: Paths, args: argparse.Namespace) -> int - Start or dry-run the port-7712 MetafoodServer HTTP portal.
  - main(cls, argv: Optional[Sequence[str]] = None, paths: Optional[Paths] = None) -> int - Parse CLI arguments and dispatch to the matching metafood handler.

### food/lib/python/mxy/food/MetafoodServer.py (446 lines, 16,771 bytes | Test: OK (food/tests/python/mxy/food/TestMetafoodServer.py))

- Summary: Port-7712 BorgWebServer portal and JSON/SVG API for mxy.food.
- WMC Imports: mxy.core (web)
- Class MetafoodServer - Composes BorgWebServer on port 7712 with nutrition JSON and SVG APIs.
  - __init__(self, paths: Optional[Paths] = None, log_path: Optional[str | Path] = None, catalog: Optional[FoodAliasCatalog] = None, dri_eval: Optional[DriEvaluator] = None, *, age: int = DriEvaluator.DEFAULT_AGE, sex: str = DriEvaluator.DEFAULT_SEX, window: int = DriEvaluator.DEFAULT_WINDOW, auth: Optional[Any] = None, policy: Optional[Any] = None, blob_store: Optional[Any] = None, cli_runner: Optional[Callable[[List[str], float], Tuple[int, str, str]]] = None, clock_fn: Callable[[], float] = time.time, cors_origin: str = '*') -> None - Bind metafood engines, RBAC policy, BlobStoreAdapter, and Borg.
  - resolveLogPath(self) -> Optional[Path] - Resolve explicit log, newest personal *.log, or tracked fixture.
  - loadState(self, *, age: Optional[int] = None, sex: Optional[str] = None, window: Optional[int] = None) -> Dict[str, Any] - Evaluate active 2026.log file and compute DRI series report.
  - stageBundle(self, *, age: Optional[int] = None, sex: Optional[str] = None, window: Optional[int] = None) -> Dict[str, Any] - Stage zero-CDN DRI dashboard and JSON artifacts into BlobStore.
  - dispatchRequest(self, method: str, raw_target: str, headers: Optional[Mapping[str, str]] = None, body: bytes = b'') -> Tuple[int, Dict[str, str], Iterator[bytes]] - Route /api/* nutrition endpoints and delegate Borg + web assets.
  - createHttpServer(self, host: str = '127.0.0.1', port: Optional[int] = None, bind_and_activate: bool = True) -> ThreadingHTTPServer - Create a ThreadingHTTPServer bound to MetafoodServer on port 7712.

### food/lib/python/mxy/food/NutrientCalculator.py (318 lines, 12,880 bytes | Test: OK (food/tests/python/mxy/food/TestNutrientCalculator.py))

- Summary: Gram-weighted macro/micronutrient calculator and QS JSONL exporter.
- WMC Imports: mxy.core (workspace)
- Class NutrientCalculator - Evaluates parsed 2026.log entries into gram-weighted nutrient totals.
  - __init__(self, catalog: Optional[FoodAliasCatalog] = None) -> None - Bind a FoodAliasCatalog for two-tier nutrient resolution.
  - emptyTotals(self) -> Dict[str, float] - Return a zeroed nutrient totals dict across all catalog keys.
  - evalEntry(self, entry: Mapping[str, Any]) -> Dict[str, Any] - Compute gram-weighted nutrient totals for one parsed food entry.
  - evalMeal(self, meal: Mapping[str, Any]) -> Dict[str, Any] - Aggregate evaluated food entries for one meal block.
  - evalDay(self, day: Mapping[str, Any]) -> Dict[str, Any] - Aggregate evaluated meals for one YYYY-MM-DD log day.
  - evalDoc(self, parsed_doc: Mapping[str, Any]) -> Dict[str, Any] - Evaluate an entire LogParser document across all days.
  - evalFile(self, path: str | Path) -> Dict[str, Any] - Parse and evaluate a 2026.log file from disk.
  - toExportRecords(self, eval_doc: Mapping[str, Any], scope: str = 'default') -> List[Dict[str, Any]] - Build canonical meal and day JSONL export dicts for QS ingestion.
  - writeExportJsonl(self, eval_doc: Mapping[str, Any], out_path: str | Path, scope: str = 'default') -> Dict[str, Any] - Atomically write canonical QS food export records as JSONL.

### food/lib/python/mxy/food/Paths.py (102 lines, 3,652 bytes | Test: OK (food/tests/python/mxy/food/TestPaths.py))

- Summary: Zero-CWD workspace, catalog, fixture, log, and chart path resolver.
- WMC Imports: mxy.core (workspace)
- Class Paths(_BasePaths) - Resolves tracked catalogs/fixtures and gitignored runtime directories.
  - __init__(self, projects_root: Optional[str | Path] = None, explicit_data_dir: Optional[str | Path] = None, environ: Optional[Mapping[str, str]] = None) -> None - Anchor metafood project paths strictly without Path.cwd().
  - dataDir(self) -> Path - Return active food/data root directory.
  - catalogDir(self) -> Path - Return tracked food/data/catalog directory.
  - catalogPath(self) -> Path - Return tracked USDA and branded seed catalog JSON path.
  - driBoundsPath(self) -> Path - Return tracked National Academies age/sex DRI bounds JSON path.
  - overridePath(self) -> Path - Return optional gitignored local catalog override JSON path.
  - fixturesDir(self) -> Path - Return tracked food/data/fixtures directory.
  - sampleLogPath(self) -> Path - Return tracked multi-month sample_2026.log fixture path.
  - logsDir(self) -> Path - Return gitignored personal food logs directory.
  - exportsDir(self) -> Path - Return gitignored QS-bridge JSONL exports directory.
  - chartsDir(self) -> Path - Return gitignored SVG and HTML band-chart output directory.
  - webDir(self) -> Path - Return static zero-CDN web dashboard directory.
  - portalBundleDir(self) -> Path - Return gitignored staged BorgWebServer bundle directory.
