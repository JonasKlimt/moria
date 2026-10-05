"""Shared fixtures: a throwaway Brightway project with a synthetic foreground and stub background.

The project lives in a temporary directory (BRIGHTWAY2_DIR is set before bw2data is imported),
so the user's real Brightway projects are never touched. It contains:

- biosphere3: stub biosphere flows from tests/data/background.yml
- bg_test: stub background providers from tests/data/background.yml (production exchange only)
- fg_test: synthetic foreground imported from tests/data/fg_test.xlsx
"""

import atexit
import copy
import hashlib
import math
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any

_BW_DIR = tempfile.mkdtemp(prefix="simpl_minerals_bw_")
os.environ["BRIGHTWAY2_DIR"] = _BW_DIR
atexit.register(shutil.rmtree, _BW_DIR, ignore_errors=True)

import bw2data as bd  # noqa: E402
import bw2io as bi  # noqa: E402
import pytest  # noqa: E402
import yaml  # noqa: E402

from simpl_minerals.extract.extract_additional_lcis import extract_additional_lcis  # noqa: E402
from simpl_minerals.extract.extract_db import extract_activity_db  # noqa: E402
from simpl_minerals.extract.extract_parameters import extract_parameter_excel  # noqa: E402
from simpl_minerals.transform.parametrization import apply_parameters  # noqa: E402

DATA_DIR = Path(__file__).parent / "data"
FG_FILE = DATA_DIR / "fg_test.xlsx"
BACKGROUND_FILE = DATA_DIR / "background.yml"
PARAMETER_FILE = DATA_DIR / "test_parameters.xlsx"

PROJECT = "simpl_minerals_test"
FG_DB = "fg_test"
BG_DB = "bg_test"
BIOSPHERE_DB = "biosphere3"

Activities = list[dict[str, Any]]
# (activity name, activity location, exchange name)
ExchangeKey = tuple[str, str, str]


def _code(*parts: Any) -> str:
    """Deterministic Brightway code from the identifying fields of a stub entry."""
    return hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()


def _write_background() -> None:
    """Write the stub biosphere and background databases described in background.yml."""
    background = yaml.safe_load(BACKGROUND_FILE.read_text(encoding="utf8"))

    biosphere = {}
    for flow in background["biosphere"]:
        categories = tuple(flow["categories"])
        flow_type = "natural resource" if categories[0] == "natural resource" else "emission"
        biosphere[(BIOSPHERE_DB, _code(flow["name"], categories, flow["unit"]))] = {
            "name": flow["name"],
            "categories": categories,
            "unit": flow["unit"],
            "type": flow_type,
        }
    bd.Database(BIOSPHERE_DB).write(biosphere)

    providers = {}
    for provider in background["technosphere"]:
        key = (
            BG_DB,
            _code(provider["name"], provider["reference product"], provider["location"]),
        )
        providers[key] = {
            "name": provider["name"],
            "reference product": provider["reference product"],
            "unit": provider["unit"],
            "location": provider["location"],
            "exchanges": [{"input": key, "amount": 1.0, "type": "production"}],
        }
    bd.Database(BG_DB).write(providers)


def _import_foreground() -> None:
    """Import fg_test.xlsx and link it to the stub background and biosphere."""
    importer = bi.ExcelImporter(FG_FILE)
    importer.apply_strategies()
    importer.match_database(BG_DB, fields=["name", "unit", "reference product", "location"])
    unlinked = list(importer.unlinked)
    if unlinked:
        listed = "\n".join(f"  {exc.get('name')!r} ({exc.get('location')})" for exc in unlinked)
        raise RuntimeError(f"fg_test.xlsx has exchanges missing in background.yml:\n{listed}")
    importer.write_database()


@pytest.fixture(scope="session", autouse=True)
def bw_project() -> str:
    """Create the throwaway test project once per session and make it current."""
    assert Path(bd.projects.dir).resolve().is_relative_to(Path(_BW_DIR).resolve())
    bd.projects.set_current(PROJECT)
    if FG_DB not in bd.databases:
        _write_background()
        _import_foreground()
    return PROJECT


@pytest.fixture(scope="session")
def _fg_extracted(bw_project: str) -> Activities:
    activities, _ = extract_activity_db(FG_DB)
    return activities


@pytest.fixture
def fg_activities(_fg_extracted: Activities) -> Activities:
    """Fresh wurst copy of the synthetic foreground."""
    return copy.deepcopy(_fg_extracted)


@pytest.fixture(scope="session")
def parameters() -> dict[str, dict[str, Any]]:
    """All scenarios of tests/data/test_parameters.xlsx."""
    return extract_parameter_excel(PARAMETER_FILE)


@pytest.fixture
def run_scenario(fg_activities: Activities, parameters: dict[str, dict[str, Any]]):
    """Return a function that parametrizes the foreground for one scenario of the test file.

    The function returns (before, after): the foreground plus the additional inventories
    needed by the scenario, before and after apply_parameters. This mirrors one scenario of
    the pipeline without the Brightway export.
    """

    def _run(scenario: str) -> tuple[Activities, Activities]:
        scenario_parameters = parameters[scenario]
        before = fg_activities + extract_additional_lcis(
            bg_db=BG_DB, parameters_dict=scenario_parameters
        )
        after = apply_parameters(copy.deepcopy(before), scenario_parameters, BG_DB)
        return before, after

    return _run


def exchange_amounts(activities: Activities) -> dict[ExchangeKey, float]:
    """Sum exchange amounts per (activity name, activity location, exchange name).

    Production exchanges are skipped. Summing matches the matrix view: two exchanges from the
    same provider count as one entry.
    """
    amounts: dict[ExchangeKey, float] = {}
    for activity in activities:
        for exchange in activity.get("exchanges", []):
            if exchange.get("type") == "production":
                continue
            key = (activity["name"], activity.get("location"), exchange["name"])
            amounts[key] = amounts.get(key, 0.0) + exchange["amount"]
    return amounts


def workbook_amounts(path: Path) -> dict[ExchangeKey, float]:
    """Exchange amounts as typed in a Brightway Excel workbook, keyed like exchange_amounts."""
    return exchange_amounts(bi.ExcelImporter(path).data)


def changed_amounts(before: Activities, after: Activities) -> dict[ExchangeKey, float]:
    """Return the new amount of every exchange that changed or was added (removed -> 0.0)."""
    old, new = exchange_amounts(before), exchange_amounts(after)
    return {
        key: new.get(key, 0.0)
        for key in old.keys() | new.keys()
        if not math.isclose(old.get(key, 0.0), new.get(key, 0.0), rel_tol=1e-9, abs_tol=1e-12)
    }
