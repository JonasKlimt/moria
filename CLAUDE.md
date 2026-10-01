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
python -m pytest tests/test_parametrization.py::TestApplyParameterMapping::test_apply_parameters_efficiency_gains_scenario -v
```

Set `LCI_MODEL_PROFILE=1` to print per-stage and per-parameter timings from `parametrize_inventories` and `apply_parameters`.

Docs:

```bash
python -m sphinx -M html source build -c . 
```
(run from `docs/`)

Lint/format targets in the `Makefile` (`make lint`, `make format`) still reference the old package name `parametrized_lci_model_mineralsupplychain` and will fail; run `black`/`isort`/`flake8` on `simpl_minerals` directly. Config lives in `pyproject.toml` (black line-length 99, isort black profile) and `setup.cfg` (flake8).

### Tests that need a local Brightway project

Most tests monkeypatch the pipeline and run anywhere, but some hit real local Brightway projects and ecoinvent data that only exist on the author's machine:

- `tests/test_extract_db.py` — project `test_paramLCImodel`
- `tests/test_parametrization.py` — project `test_paramLCImodel_bw2`, database `Niobium`, background `ecoinvent-3.10-cutoff`

These fail with a missing-project/database error elsewhere; that is environmental, not a regression. `tests/test_extract_iam_parameters.py` skips itself if `xarray` is absent.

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
- `extract/extract_parameters.py` — Excel → `{scenario: {parameter: {value, default, location}}}`. Validates values are blank or numeric, in `[0, 1]`, and that parameters containing "tailings" sum to ≤ 1. Columns `default`, `description`, `location` are metadata, not scenarios. Entries carry `relative_to_default: True`, so non-ore-grade handlers receive `scenario − default` (blank default = 0; below-default is clipped with a warning) via `utils/parameter_value_utils.resolve_parameter_value`; ore-grade handlers (those declaring `parameter_default_value`, tracked in `handlers.DEFAULT_BASED_PARAMETERS`) and IAM input keep absolute values.
- `extract/extract_iam_parameters.py` — same nested shape from premise IAM xarray data via `config/iam_variable_mapping.yml`; expands one entry per region (locations from `region_mapping`, `world` → `["GLO", "RoW"]`), clipping values to `[0, 1]`.
- `extract/extract_additional_lcis.py` — imports extra inventories from `data/additional_inventories.xlsx` (one worksheet per inventory group) and links their technosphere exchanges to the background. Only sheets needed by active parameters are imported, except in superstructure mode where all are.
- `transform/parametrization.py` — the matcher. `apply_parameters()` walks `config/parameter_mapping.yml` and, for each parameter, resolves candidate activities by material × stage × location and candidate exchanges by flow selector/type, then dispatches to a handler. Modified exchanges get an appended `comment` recording the delta.
- `transform/handlers.py` — one function per parameter, registered by name via `@register_handler("...")` into `PARAMETER_HANDLERS`, mutating the exchange in place. Baseline constants come from `config/model_variables.yml` through `model_var()`.
- `load/export_db.py` — writes to Brightway (overwriting an existing db of that name) or returns the wurst list.

### The three config files that drive behaviour

Adding or changing a parameter almost always means touching these together, not the Python matcher:

- `config/parameter_mapping.yml` — which flows a parameter targets: `material`/`materials`, `stage`/`stages`, and per-exchange-type `technosphere`/`biosphere`/`production` blocks with `names_included` / `names_excluded`. A legacy flat `names_included` form (no type block) is still supported. `"all"` is a wildcard for material, stage, and flow name.
  - A `stage` that is a configured stage key matches via its aliases; any other stage text is used literally as a case-insensitive substring filter on activity names, searched over *all* activities (e.g. `stage: "Al ingot production"`).
  - Stage and flow selectors (`names_included` / `names_excluded`) accept name expressions: `" + "` (space-padded) = AND, `" | "` (space-padded) = OR, binding tighter than AND. `+` without spaces (`[P+R]`) is literal. Stage keys inside a combination still expand to aliases. Parsed by `_parse_name_expression` in `transform/parametrization.py`. The rule is also documented at the top of the YAML file and in `docs/source/parameters.rst`.
  - Typed blocks only match exchanges of that type, so an activity's own production exchange is never selected even when its name matches.
- `config/mineral_dataset_naming_convention.yml` — `stage_aliases` and `material_aliases`. Matching is plain case-insensitive substring against the activity *name*, so this file is what couples the model to a given database's naming (e.g. `[M]`, `[C+`, `Cu `). Extending the model to a new database or mineral usually starts here.
- `config/model_variables.yml` — baseline constants (e.g. ore-grade → energy relations as `{a, b}` pairs).

A parameter present in `parameter_mapping.yml` with no matching entry in `PARAMETER_HANDLERS` raises `ValueError` at apply time; the mapping and the handler registry must stay in sync.

### Adding a new parameter

New parameters are added through the mapping and a handler, not by changing the matcher:

1. Add an entry in `config/parameter_mapping.yml` (material, stage, typed flow blocks).
2. Add a handler in `transform/handlers.py` decorated with `@register_handler("<same name>")`, in the section matching the Klimt et al. (2026) classification.
3. Put constants in `config/model_variables.yml` and read them via `model_var()`; don't hardcode them in the handler.
4. If the parameter needs an extra inventory, add a worksheet to `data/additional_inventories.xlsx` named exactly like the parameter; otherwise the sheet is imported regardless of whether the parameter is active (see `_should_import_sheet`, and `DEPENDENT_SHEETS_BY_PARAMETER` for sheets shared between parameters).
5. Document it in `docs/source/parameters.rst` (and add sources to `docs/source/references.rst`), and add tests with synthetic wurst activities (see `tests/test_new_technology_parameters.py`).

### Handler contract

Handlers are called as `handler(activity, exchange, activities, parameter_value, bg_db, parameter_default_value=..., parameter_name=...)`. The `register_handler` wrapper inspects each function's signature and only forwards `parameter_default_value` / `parameter_name` to handlers that declare them, so a handler may take just the five positional arguments. Handlers mutate `exchange` (and may append to `activity["exchanges"]` or read `activities`) and return `None`.

Exchanges added *during* one parameter entry's pass are not reprocessed by that same entry — `apply_parameters` snapshots exchange counts per activity before each entry — but they are visible to later parameter entries. A `modified_exchanges` set also prevents the same exchange being hit twice by overlapping location entries of one parameter.

`utils/` holds the shared machinery handlers lean on: `db_modification_utils.py` (adding exchanges sourced from background or additional inventories, with cached provider indexes), `energy_conversion_utils.py` (carrier inference and energy-unit conversion), `direct_emissions_utils.py` (scaling biosphere flows with fuel changes), `ore_grade_utils.py`.

## Conventions

- Type hints and Google-style docstrings with an Args/Returns/Raises block on public functions; private helpers are prefixed `_`.
- The pipeline prints a running human-readable log (banner lines of dashes). Keep that style when adding stages.
- `main.py` is indented with tabs; the rest of the package uses spaces. Match the file you are editing.
