# WORKSPACE INVENTORY: projects
Scope: food | Listed Files: 32 (218.3K) | Collapsed Cache Dirs: 2 (4 files)

## food (5 files, 13.4K)
- .gitignore | 714B 39L 12-27
- LICENSE | 10.5K 190L 12-27
- Makefile | 1.5K 35L 12-26
- project.json | 231B 13L 12-26 | json:dict(schema_version,name,port,+4)
- README.md | 521B 21L 12-27

## food/bin (1 files, 649B)
- food.py | 649B 25L 12-26 | cli; fn:main

## food/data (0 files, 0B)
- [cache/archive] exports/ | 1 files, 35.4K (collapsed)
- [cache/archive] portal_bundle/ | 3 files, 90.3K (collapsed)

## food/data/catalog (2 files, 33.3K)
- dri_bounds.json | 8.1K 209L 12-22 | json:dict(schema_version,source,default_profile,+2)
- usda_branded_catalog.json | 25.2K 401L 12-22 | json:dict(schema_version,source,nutrients,+3)

## food/data/fixtures (1 files, 2.8K)
- sample_2026.log | 2.8K 92L 12-22

## food/docs (5 files, 22.8K)
- AGENTS.md | 2.9K 44L 12-26
- CLI.md | 1.3K 24L 12-26
- DECISIONS.md | 2.7K 50L 12-22
- DESIGN.md | 3.9K 70L 12-26
- INTERFACE.md | 12.0K 120L 12-27

## food/lib/python/mxy/food (9 files, 97.2K)
- __init__.py | 1.6K 50L 12-26 | cls:_MetafoodModule(0m)
- BandChartRenderer.py | 16.9K 497L 12-26 | ✓test; cls:BandChartRenderer(3m:renderSvg,renderDashboard,writeCharts)
- DriEvaluator.py | 9.2K 252L 12-22 | ✓test; cls:DriEvaluator(7m:normSex,ageBand,nutrientUnit,profileBounds,classify,evalDay,evalSeries)
- FoodAliasCatalog.py | 9.7K 250L 12-22 | ✓test; cls:FoodAliasCatalog(8m:fromDict,nutrientKeys,nutrientUnits,resolveFood,resolveRecipe,resolveAny,search,summary)
- LogParser.py | 12.0K 352L 12-22 | ✓test; cls:LogParser(7m:normSlug,normUnit,toGrams,extractMeta,parseIngredient,parseText,parseFile)
- MetafoodCli.py | 15.3K 395L 12-26 | ✓test; cls:MetafoodCli(9m:buildParser,runParse,runReport,runCharts,runExport,runCatalog,runStage,runServe,+1)
- MetafoodServer.py | 16.4K 446L 12-26 | ✓test; cls:MetafoodServer(5m:resolveLogPath,loadState,stageBundle,dispatchRequest,createHttpServer)
- NutrientCalculator.py | 12.6K 318L 12-26 | ✓test; cls:NutrientCalculator(8m:emptyTotals,evalEntry,evalMeal,evalDay,evalDoc,evalFile,toExportRecords,writeExportJsonl)
- Paths.py | 3.6K 102L 12-26 | ✓test; cls:Paths(12m:dataDir,catalogDir,catalogPath,driBoundsPath,overridePath,fixturesDir,sampleLogPath,logsDir,+4)

## food/tests/python/mxy/food (8 files, 42.2K)
- TestBandChartRenderer.py | 3.8K 102L 12-26 | cli; cls:TestBandChartRenderer(5m)
- TestDriEvaluator.py | 4.1K 98L 12-26 | cli; cls:TestDriEvaluator(7m)
- TestFoodAliasCatalog.py | 4.5K 117L 12-26 | cli; cls:TestFoodAliasCatalog(6m)
- TestLogParser.py | 6.1K 148L 12-26 | cli; cls:TestLogParser(8m)
- TestMetafoodCli.py | 6.8K 171L 12-26 | cli; cls:TestMetafoodCli(9m)
- TestMetafoodServer.py | 7.0K 154L 12-26 | cli; cls:TestMetafoodServer(7m)
- TestNutrientCalculator.py | 5.1K 126L 12-26 | cli; cls:TestNutrientCalculator(8m)
- TestPaths.py | 4.8K 121L 12-26 | cli; cls:TestPaths(6m)

## food/web (1 files, 6.0K)
- index.html | 6.0K 123L 12-22
