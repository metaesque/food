PROJECT_DESC := MetaFood 2026.log nutrition DSL, USDA/DRI engine, and port-7712 portal
PROJECT_BUILD_TARGETS := stage-web charts

include ../.Makefile.inherit

.PHONY: parse report charts export-qs catalog stage-web serve serve-local web

parse: ## Parse active 2026.log or sample fixture and print <=80-col summary
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" parse

report: ## Evaluate active log against age/sex DRI corridor bounds
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" report

charts: ## Render zero-CDN multi-month DRI corridor SVG and HTML charts
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" charts

export-qs: ## Export evaluated meals and days to QS-ready JSONL under data/exports
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" export-qs

catalog: ## List tracked two-tier USDA foods, branded aliases, and recipes
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" catalog

catalog-%: ## Search USDA, branded, and recipe catalog by substring (e.g. catalog-salmon)
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" catalog "$*"

stage-web: ## Stage public DRI dashboard artifacts into data/portal_bundle
	@$(PYTHON) "$(PROJECT_DIR)/bin/food.py" stage-web

serve: ## Launch MetaFood BorgWebServer portal on 127.0.0.1:7712
	@PORT=7712 $(PYTHON) "$(PROJECT_DIR)/bin/food.py" serve

serve-local: ## Launch loopback-only local-root MetaFood portal on 127.0.0.1:7712
	@PORT=7712 $(PYTHON) "$(PROJECT_DIR)/bin/food.py" serve --host 127.0.0.1 --local-root

web: serve ## Backward-compatible alias for serve on 127.0.0.1:7712
