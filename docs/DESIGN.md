# MetaFood Architecture and Design

MetaFood is a flat sibling project under PROJECTS_ROOT providing a deterministic
2026.log nutrition Meta-DSL parser, a two-tier USDA FoodData Central and branded
product catalog, an age/sex Dietary Reference Intake (DRI) corridor evaluator,
zero-CDN multi-month SVG/HTML band charts, and a local BorgWebServer portal on
port 7712.

## 1. 2026.log Meta-DSL Grammar

LogParser processes UTF-8 plain-text logs line-by-line with zero external
parser dependencies:

- **Day Headers:** Match bare ISO dates (YYYY-MM-DD) or prefixed day:
  YYYY-MM-DD lines with optional @ location and #: note metadata.
- **Meal Headers:** Match known meal keywords (breakfast, brunch, lunch,
  dinner, supper, snack, snacks, preworkout, postworkout, supplements) or
  explicit meal: label headers with optional % HH:MM time and @ location.
- **Location and Time Tags:** Parse % HH:MM timestamps into zero-padded 24-hour
  clock strings and @ locations as bare tokens or single/double-quoted phrases.
  Entries inherit meal and day locations when omitted.
- **Scoped and Leaf Notes:** Ignore standard # comments; attach standalone #:
  lines to the active meal (or active day before any meal) and inline trailing
  #: text to the individual food entry.
- **Ingredients and Modifiers:** Split optional food: label: prefixes and
  comma-separated ingredient tokens supporting + (add), - (subtract), and %
  (scale serving or existing recipe mass) modifiers, explicit units (g, kg, mg,
  ml, oz, lb, cup, tbsp, tsp, scoop, slice, unit), and unitless gram fallback.

## 2. Two-Tier Catalog and Gram-Weighted Engine

FoodAliasCatalog merges tracked usda_branded_catalog.json with an optional
gitignored local_override.json (or WMC_METAFOOD_CATALOG_OVERRIDE):

- **Tier-1 USDA Foods:** Reference per-100g profiles across 6 macros (kcal,
  protein_g, carbs_g, fat_g, fiber_g, sugar_g) and 14 micronutrients
  (sodium_mg, potassium_mg, calcium_mg, iron_mg, magnesium_mg, zinc_mg,
  vit_a_mcg, vit_c_mg, vit_d_mcg, vit_e_mg, vit_k_mcg, vit_b12_mcg,
  folate_mcg, omega3_g) with default serving weights and unit gram tables.
- **Tier-2 Branded Aliases and Recipes:** Map commercial product slugs either
  to a Tier-1 usda_ref with brand serving overrides or to standalone per-100g
  label profiles, and expand composite recipes into constituent gram masses.
- **NutrientCalculator:** Applies +, -, and % ingredient tokens to resolve net
  grams per food, computes item, meal, and day totals, tracks unresolved slugs
  non-fatally, and writes deterministic content_sha256 JSONL export records.

## 3. DRI Corridors, Zero-CDN Charts, and Port-7712 Portal

- **DriEvaluator:** Loads tracked dri_bounds.json covering National Academies
  RDA/AI minimums and UL/AMDR maximums across adult male and female age bands
  (19-30, 31-50, 51-70, 71+; default 57M). Classifies each day as below,
  within, above, or unbounded and computes trailing rolling averages and period
  compliance percentages.
- **BandChartRenderer:** Emits pure inline SVG horizontal corridor charts with
  shaded target bands, dashed MIN/MAX lines, monthly YYYY-MM gridlines, daily
  polylines, rolling average curves, and status-colored points inside a
  standalone zero-CDN HTML dashboard.
- **MetafoodServer (Port 7712):** Composes mxy.core.web.BorgWebServer for
  /healthz, /statusz, /artifactz, /actionz, and static web/index.html while
  serving /api/summary, /api/days, /api/days/YYYY-MM-DD, /api/dri, /api/catalog,
  and /api/charts/NUTRIENT.svg.

## 4. Decoupled QS Food Stream Bridge

MetaFood and QS remain strictly import-isolated. Running make -C metafood
export-qs writes versioned JSONL records (record_kind food_meal and food_day,
schema_version 1, deterministic content_sha256) to food/data/exports/. The
downstream mxy.qs.streams.food plugin ingests those JSONL files into Tier-1
SeekablePackShard shards and Tier-2 QsEvent daily ledgers without importing any
module from mxy.food.
