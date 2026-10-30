# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`simpl_minerals` is a parametrized LCI model for mineral supply chains (SIMPL-M approach, Klimt et al. 2026). It takes an existing life cycle inventory database (Brightway or wurst), applies user- or IAM-derived parameter assumptions to matching activity exchanges, and writes modified database(s) back out.

Python is pinned to <3.12 because of the `wurst` dependency.

## Commands

```bash
conda env create -f environment.yml && conda activate simpl_minerals
pip install -e .
```

```bash
python -m pytest tests
```

Single test / single test function:

```bash
python -m pytest "tests/test_parameters_isolated.py::test_parameter_changes_exactly_the_expected_flows[mine electrification]" -v
```

Set `LCI_MODEL_PROFILE=1` to print per-stage and per-parameter timings from `parametrize_inventories` and `apply_parameters`.

Docs:

```bash
python -m sphinx -M html source build
```
(run from `docs/`; `conf.py` lives in `docs/source/`, pages are listed in `docs/source/index.rst`; files in the repo are linked with the `:repo:` role defined in `conf.py`)

Lint/format targets in the `Makefile` (`make lint`, `make format`) still reference the old package name `parametrized_lci_model_mineralsupplychain` and will fail; run `black`/`isort`/`flake8` on `simpl_minerals` directly. Config lives in `pyproject.toml` (black line-length 99, isort black profile) and `setup.cfg` (flake8).

### Test setup

The suite runs anywhere, without ecoinvent. `tests/conftest.py` points `BRIGHTWAY2_DIR` at a temporary directory **before** `bw2data` is imported and builds a throwaway project `simpl_minerals_test` once per session (real projects are never touched):

- `tests/data/background.yml` — hand-maintained stub background (`bg_test`, providers with only a production exchange) and biosphere (`biosphere3`). It must contain every provider/flow that `tests/data/fg_test.xlsx`, `data/additional_inventories.xlsx` and handler lookups need; `test_additional_inventories.py::test_all_additional_exchanges_link_to_the_background` lists missing entries in YAML form.
- `tests/data/fg_test.xlsx` — synthetic foreground (Brightway Excel format) with targets and decoys for every parameter (activity comments say which).
- `tests/data/test_parameters.xlsx` — the one parameter file: `baseline`, one `only_<parameter>` column per parameter (value 0.5, ore grade 2% → 1%; `energy efficiency P/R` has default 0.2 and value 0.7), `all`, `below_default`, `location_rows`.
- `tests/expected_changes.py` — the spec: every exchange each parameter must change, as hand-written formulas. Original amounts are read from `fg_test.xlsx` (`FG`, `fg(activity, location)`), constants from `model_var()` and the factor tables in `utils/` — no amounts or constants are typed in twice. `test_parameters_isolated.py` asserts the change set is exactly this, nothing more.

`test_config_consistency.py` fails when mapping, handlers, worksheets, the test scenarios and the spec disagree about the parameter list.

## Architecture

Single public entry point: `parametrize_inventories()` in [main.py](simpl_minerals/main.py), re-exported from the package `__init__`. Everything is a classic extract → transform → load pipeline over **wurst format** (a list of activity dicts, each with an `exchanges` list). Brightway input is converted to wurst on the way in and written back on the way out; wurst input passes straight through.

### Invocation modes

`_resolve_mode()` picks the mode from the argument combination — there is no mode flag other than `superstructure`:

1. `mode_1_brightway_excel` — `fg_db` str + `excel_filepath` + `bg_db`. Writes one Brightway db per scenario, named `{fg_db}_{scenario}`.
2. `mode_2_wurst_excel` — `fg_db` wurst list + `excel_filepath`. Needs exactly one scenario (auto-picked if the file has only one); `fg_db` doubles as the background. The list is deep-copied so the caller's db is untouched.
3. `mode_3_wurst_iam` — `fg_db` wurst list + `iam_data`. Always a single synthetic scenario named `"iam"`.
4. `mode_4_brightway_superstructure` — mode 1 inputs plus `superstructure=True`. Writes one base db `{fg_db}_superstructure` containing **all** additional inventories, plus a scenario difference file (`load/export_scenario_difference.py`) describing every exchange that differs per scenario. Always spans all scenarios.

For brightway multi-scenario runs each scenario re-extracts the source db fresh rather than deep-copying.

### Pipeline stages

- `extract/extract_db.py` — format detection + wurst conversion; also prints how many activity names match the naming convention (a low match count is the usual reason "nothing happened").
- `extract/extract_parameters.py` — Excel → `{scenario: {parameter: {value, default, location}}}`; a parameter listed in several rows (one per location) becomes a list of entries, the same shape the IAM path produces. Validates values are blank or numeric, in `[0, 1]`, that each `share_group` sums to ≤ 1 per location, that active ore grades have a default, and that no parameter is listed twice for one location; unknown parameter names only print a warning. Columns `default`, `description`, `location`, `activity` are metadata, not scenarios. `location` (exact match) and `activity` (case-insensitive substring of the activity name) scope a row; each cell may hold several `;`-separated entries (validated in `_validate_scope_cells`); `apply_parameters` applies a parameter's rows by specificity (activity+location, activity, location, none) via `_active_entries`/`_plan_scopes`, and an activity already modified by a more specific row of the same parameter is skipped. Scope helpers live in `utils/parameter_scope_utils.py`. Entries carry `relative_to_default: True`, so non-ore-grade handlers receive `scenario − default` (blank default = 0; below-default is clipped with a warning) via `utils/parameter_value_utils.resolve_parameter_value`; ore-grade handlers (those declaring `parameter_default_value`, tracked in `handlers.DEFAULT_BASED_PARAMETERS`) and IAM input keep absolute values.
- `extract/extract_iam_parameters.py` — same nested shape from premise IAM xarray data via `config/iam_variable_mapping.yml`; expands one entry per region (locations from `region_mapping`, `world` → `["GLO", "RoW"]`), clipping values to `[0, 1]`.
- `extract/extract_additional_lcis.py` — imports extra inventories from `data/additional_inventories.xlsx` (one worksheet per inventory group) and links their technosphere exchanges to the background. Only sheets needed by active parameters are imported, except in superstructure mode where all are.
- `transform/parametrization.py` — the matcher. `apply_parameters()` walks `config/parameter_mapping.yml` and, for each parameter, resolves candidate activities by material × stage × location and candidate exchanges by flow selector/type, then dispatches to a handler. Modified exchanges get an appended `comment` recording the delta.
- `transform/handlers.py` — one function per parameter, registered by name via `@register_handler("...")` into `PARAMETER_HANDLERS`, mutating the exchange in place. Baseline constants come from `config/model_variables.yml` through `model_var()`.
- `load/export_db.py` — writes to Brightway (overwriting an existing db of that name) or returns the wurst list.

### The three config files that drive behaviour

Adding or changing a parameter almost always means touching these together, not the Python matcher:

- `config/parameter_mapping.yml` — which flows a parameter targets: `material`/`materials`, an `activity` block (`names_included` / optional `names_excluded`), and per-exchange-type `technosphere exchange`/`biosphere exchange` blocks with `names_included` / `names_excluded`. The old keys (`stage`, `technosphere`, `biosphere`, `production`) raise a `ValueError`. A legacy flat `names_included` form (no type block) is still supported. `"all"` is a wildcard for material, activity `names_included`, and flow name.
  - An `activity` `names_included` entry that is a configured stage key matches via its aliases; any other text is used literally as a case-insensitive substring filter on activity names, searched over *all* activities (e.g. `names_included: "Al ingot production"`). `activity` `names_excluded` drops activities matching any of its selectors (same syntax), e.g. biobased reductant excludes `"anode"` and `"synthetic graphite"`.
  - Stage and flow selectors (`names_included` / `names_excluded`) accept name expressions: `" + "` (space-padded) = AND, `" | "` (space-padded) = OR, binding tighter than AND. `+` without spaces (`[P+R]`) is literal. Stage keys inside a combination still expand to aliases. Parsed by `_parse_name_expression` in `transform/parametrization.py`. The rule is also documented at the top of the YAML file and in `docs/source/parameters.rst`.
  - Exchange blocks only match exchanges of that type, so an activity's own production exchange is never selected even when its name matches.
  - `categories_included` in a typed block filters on the exchange's top-level category (water parameters use `["natural resource"]` so water emissions are not touched).
  - `resource_metals` on an ore grade flow entry lists the target metals whose in-ground flow scales with G1/G0 (`ORE_GRADE_METAL_RELATION`, a=1, b=1) instead of 1/G; it is forwarded to handlers declaring a `resource_metals` argument. By-product metals are put into the biosphere `names_excluded` so they stay unchanged.
  - `share_group` on a parameter makes its members split the same *original* flow (`apply_parameters` rescales later members to the remaining share via `_share_of_remaining`), so the order in the YAML does not change the split. Members exclude each other's substitutes via `names_excluded`.
  - Efficiency parameters come as M/C and P/R pairs. The M/C entries exclude purification/refining activities and the P/R entries do not exclude mining/concentration ones, so an activity matching both stage groups (e.g. `[M+C+P+R]`) only gets the P/R parameter.
  - Apart from share groups, parameters stack in YAML order: exchanges added by one parameter are matched by later ones (e.g. material efficiency also cuts hydrogen added by high T heat via H2).
- `config/mineral_dataset_naming_convention.yml` — `stage_aliases` and `material_aliases`. Matching is plain case-insensitive substring against the activity *name*, so this file is what couples the model to a given database's naming (e.g. `[M]`, `[C+`, `" Cu "`). Two-letter element symbols carry a leading space and the name is matched with a space prepended, so `" Al "` matches `Al ingot…` but not `Coal ingot…`. Extending the model to a new database or mineral usually starts here.
- `config/model_variables.yml` — baseline constants (e.g. ore-grade → energy relations as `{a, b}` pairs; `ORE_GRADE_GENERIC_RELATION` is a=1, b=-1).
- `config/ore_grade_flows.yml` — land use, in-ground resources and residue/waste flows that the ore-grade handlers scale with the generic relation instead of the commodity energy relation (split done inside `_apply_ore_grade`, not in the mapping). The parameter `ore grade other` covers the materials listed in its mapping entry (no specific relation) with the generic relation for all exchanges.

A parameter present in `parameter_mapping.yml` with no matching entry in `PARAMETER_HANDLERS` raises `ValueError` at apply time; the mapping and the handler registry must stay in sync.

### Adding a new parameter

New parameters are added through the mapping and a handler, not by changing the matcher:

1. Add an entry in `config/parameter_mapping.yml` (material, activity, exchange blocks).
2. Add a handler in `transform/handlers.py` decorated with `@register_handler("<same name>")`, in the section matching the Klimt et al. (2026) classification.
3. Put constants in `config/model_variables.yml` and read them via `model_var()`; don't hardcode them in the handler.
4. If the parameter needs an extra inventory, add a worksheet to `data/additional_inventories.xlsx` named exactly like the parameter; otherwise the sheet is imported regardless of whether the parameter is active (see `_should_import_sheet`, and `DEPENDENT_SHEETS_BY_PARAMETER` for sheets shared between parameters).
5. Document it in `docs/source/parameters.rst` (and add sources to `docs/source/references.rst`).
6. Tests: add a row and an `only_<parameter>` column to `tests/data/test_parameters.xlsx`, target/decoy activities to `tests/data/fg_test.xlsx` if needed, any new providers to `tests/data/background.yml`, and the expected changes to `tests/expected_changes.py` (`test_config_consistency.py` fails until all exist).

### Handler contract

Handlers are called as `handler(activity, exchange, activities, parameter_value, bg_db, parameter_default_value=..., parameter_name=...)`. The `register_handler` wrapper inspects each function's signature and only forwards `parameter_default_value` / `parameter_name` to handlers that declare them, so a handler may take just the five positional arguments. Handlers mutate `exchange` (and may append to `activity["exchanges"]` or read `activities`) and return `None`.

Exchanges added *during* one parameter entry's pass are not reprocessed by that same entry — `apply_parameters` snapshots exchange counts per activity before each entry — but they are visible to later parameter entries. A `modified_exchanges` set also prevents the same exchange being hit twice by overlapping location entries of one parameter.

`utils/` holds the shared machinery handlers lean on: `db_modification_utils.py` (adding exchanges sourced from background or additional inventories, with cached provider indexes), `energy_conversion_utils.py` (carrier inference and energy-unit conversion), `direct_emissions_utils.py` (scaling biosphere flows with fuel changes), `ore_grade_utils.py`.

## Conventions

- Keep `transform/handlers.py` as clean as possible: ideally one handler function per parameter and as few helper functions in that script as possible. A reader should get all the logic of a parameter from its handler alone, which calls generic, reusable helpers in `utils/` (e.g. `db_modification_utils.py`, `direct_emissions_utils.py`, `other_unit_conversion_utils.py`). Parameter-specific constants (dataset names, product names) are hardcoded in the handler itself.
- Type hints and Google-style docstrings with an Args/Returns/Raises block on public functions; private helpers are prefixed `_`.
- The pipeline prints a running human-readable log (banner lines of dashes). Keep that style when adding stages.
- Code is formatted with `black` (line length 99, spaces) and imports with `isort`.
