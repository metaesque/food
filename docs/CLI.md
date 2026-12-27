# food CLI & Make Target Reference

Auto-generated Zero-CWD CLI and Make target index for food.

## 1. Make Targets

- **make -C food parse** - Parse active 2026.log or sample fixture and print =80-col summary
- **make -C food report** - Evaluate active log against age/sex DRI corridor bounds
- **make -C food charts** - Render zero-CDN multi-month DRI corridor SVG and HTML charts
- **make -C food export-qs** - Export evaluated meals and days to QS-ready JSONL under data/exports
- **make -C food catalog** - List tracked two-tier USDA foods, branded aliases, and recipes
- **make -C food catalog-%** (pattern) - Search USDA, branded, and recipe catalog by substring (e.g. catalog-salmon)
- **make -C food stage-web** - Stage public DRI dashboard artifacts into data/portal_bundle
- **make -C food serve** - Launch MetaFood BorgWebServer portal on 127.0.0.1:7712
- **make -C food serve-local** - Launch loopback-only local-root MetaFood portal on 127.0.0.1:7712
- **make -C food web** - Backward-compatible alias for serve on 127.0.0.1:7712
- **Inherited (.Makefile.inherit):** help, test, index, bundle, bundle-dl, bundle-tests, scan, build, version-check, release-preflight, clean-temp, clean

## 2. CLI Entrypoints (bin/)

### food/bin/food.py

- **Summary:** Zero-CWD CLI entrypoint for MetaFood nutrition DSL, DRI charts, and server.
- **Invoke:** python3 food/bin/food.py
