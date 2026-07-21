"""Build and export an Activity-Browser-compatible scenario difference file (SDF).

The superstructure approach (Steubing & de Koning 2021) represents many scenarios as a
single *base* ("superstructure") inventory plus one tabular file listing, per exchange, the
value it takes in each scenario. Instead of writing one Brightway database per scenario, the
model writes the base once and this module produces the scenario difference file.

The output layout matches the file consumed by Activity Browser and produced by premise
(``;``-delimited CSV): 13 metadata columns

    from activity name, from reference product, from location, from categories,
    from database, from key,
    to activity name, to reference product, to location, to categories,
    to database, to key,
    flow type

followed by one column per scenario holding the **absolute** exchange amount in that
scenario. There is exactly one row per ``(from key, to key, flow type)`` matrix coordinate
(duplicate exchanges are summed), and a coordinate is written only when at least one scenario
differs from the base value -- so a consumer of the file overrides the base matrix only where
needed.

See ``simplm_parametrization.main.parametrize_inventories(..., superstructure=True)``.
"""

from __future__ import annotations

import copy
import inspect
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from wurst.linking import link_internal

from ..transform.parametrization import apply_parameters


# Column order of the AB / premise scenario difference file (before the scenario columns).
METADATA_COLUMNS: list[str] = [
    "from activity name",
    "from reference product",
    "from location",
    "from categories",
    "from database",
    "from key",
    "to activity name",
    "to reference product",
    "to location",
    "to categories",
    "to database",
    "to key",
    "flow type",
]

# A matrix coordinate: (from_key, to_key, flow_type).
Coordinate = tuple[tuple[str, str], tuple[str, str], str]


def _coordinate_amounts(
    activities: list[dict[str, Any]],
) -> tuple[dict[Coordinate, float], dict[Coordinate, dict[str, Any]]]:
    """Reduce a wurst activity list to matrix coordinates and their summed amounts.

    Returns a tuple ``(amounts, meta)`` where ``amounts`` maps each
    ``(from_key, to_key, flow_type)`` coordinate to the summed exchange amount (so multiple
    exchanges between the same producer/consumer are aggregated, matching one matrix cell),
    and ``meta`` maps each coordinate to its scenario-difference-file metadata columns.

    Raises:
        ValueError: If a technosphere/biosphere exchange has no resolved ``input`` (unlinked).
            Call ``wurst.linking.link_internal`` on the activities first. ``production``
            exchanges are exempt: in wurst format they usually carry no ``input`` because the
            producer is the activity itself (a matrix-diagonal self-loop).
    """
    amounts: dict[Coordinate, float] = {}
    meta: dict[Coordinate, dict[str, Any]] = {}

    for activity in activities:
        to_key = (activity.get("database"), activity.get("code"))

        for exchange in activity.get("exchanges", []):
            flow_type = exchange.get("type")
            from_key = exchange.get("input")
            if from_key is None:
                # Production (and generic-production) exchanges are the activity's own output;
                # wurst omits their 'input', so the producer is the activity itself (diagonal).
                if flow_type in ("production", "generic production"):
                    from_key = to_key
                else:
                    raise ValueError(
                        "Unlinked exchange (missing 'input') on activity "
                        f"{to_key} ({activity.get('name')!r}): {exchange}. "
                        "Run link_internal on the activities before building the SDF."
                    )
            from_key = tuple(from_key)
            coord: Coordinate = (from_key, to_key, flow_type)

            amounts[coord] = amounts.get(coord, 0.0) + float(exchange.get("amount", 0.0))

            if coord not in meta:
                if flow_type == "biosphere":
                    from_reference_product = None
                    from_location = None
                    from_categories = exchange.get("categories")
                else:
                    from_reference_product = exchange.get("product")
                    from_location = exchange.get("location")
                    from_categories = None

                meta[coord] = {
                    "from activity name": exchange.get("name"),
                    "from reference product": from_reference_product,
                    "from location": from_location,
                    "from categories": from_categories,
                    "from database": from_key[0],
                    "from key": from_key,
                    "to activity name": activity.get("name"),
                    "to reference product": activity.get("reference product"),
                    "to location": activity.get("location"),
                    "to categories": None,
                    "to database": to_key[0],
                    "to key": to_key,
                    "flow type": flow_type,
                }

    return amounts, meta


def build_scenario_difference(
    base_activities: list[dict[str, Any]],
    parameters: dict[str, dict[str, Any]],
    bg_db: str | list[dict[str, Any]],
    scenario_names: list[str] | None = None,
) -> pd.DataFrame:
    """Build the wide scenario difference file from a base inventory and scenario parameters.

    ``base_activities`` must be the full superstructure base (user foreground extended with
    *all* additional inventories) so every provider node referenced by any scenario already
    exists. For each scenario the base is deep-copied, ``apply_parameters`` is applied and
    ``link_internal`` resolves any handler-added exchanges; the resulting per-coordinate
    amounts are compared against the base.

    Args:
        base_activities: Superstructure base in wurst format (already extended and, ideally,
            re-extracted from the written base database so codes/keys are stable).
        parameters: Mapping ``{scenario_name: {parameter_name: {...}}}`` as returned by
            ``extract_parameter_excel``.
        bg_db: Background database name or wurst list, forwarded to ``apply_parameters``.
        scenario_names: Optional explicit scenario order. Defaults to ``parameters`` order.

    Returns:
        pandas.DataFrame with columns ``METADATA_COLUMNS + scenario_names``, one row per
        changed matrix coordinate, scenario columns holding absolute amounts.
    """
    scenarios = list(scenario_names) if scenario_names is not None else list(parameters.keys())

    # wurst's extract_brightway2_databases strips internal exchange 'input' links on extraction
    # (it expects link_internal to rebuild them). Rebuild them on the base so every internal
    # exchange has a resolved (database, code) provider before coordinates are read.
    link_internal(base_activities)

    base_amounts, meta = _coordinate_amounts(base_activities)

    scenario_amounts: dict[str, dict[Coordinate, float]] = {}
    for scenario in scenarios:
        working_copy = copy.deepcopy(base_activities)
        apply_parameters(working_copy, parameters[scenario], bg_db)
        # Handler-added exchanges (e.g. add_exchange_to_activity) may not carry an "input"
        # yet; resolve them against the same (already-extended) base they were created from.
        link_internal(working_copy)

        amounts, scenario_meta = _coordinate_amounts(working_copy)
        scenario_amounts[scenario] = amounts
        # Capture metadata for coordinates that only appear once a parameter is applied
        # (added exchanges absent from the base inventory).
        for coord, coord_meta in scenario_meta.items():
            meta.setdefault(coord, coord_meta)

    all_coordinates = set(base_amounts)
    for amounts in scenario_amounts.values():
        all_coordinates.update(amounts)

    rows: list[dict[str, Any]] = []
    for coord in all_coordinates:
        base_value = base_amounts.get(coord, 0.0)
        values = [scenario_amounts[s].get(coord, base_value) for s in scenarios]

        # Skip coordinates that equal the base value in every scenario: the base database
        # already carries the correct value, so no override row is needed.
        if all(value == base_value for value in values):
            continue

        row = dict(meta[coord])
        for scenario, value in zip(scenarios, values):
            row[scenario] = value
        rows.append(row)

    print(
        f"Scenario difference file: {len(rows)} changed exchange(s) across "
        f"{len(scenarios)} scenario(s)."
    )

    return pd.DataFrame(rows, columns=METADATA_COLUMNS + scenarios)


def export_scenario_difference_file(df: pd.DataFrame, path: str | os.PathLike[str]) -> Path:
    """Write the scenario difference DataFrame to a ``;``-delimited CSV (AB / premise style).

    Args:
        df: Scenario difference file as built by ``build_scenario_difference``.
        path: Destination path. Must have a ``.csv`` suffix.

    Returns:
        The resolved ``Path`` the file was written to.
    """
    path = Path(path)
    if path.suffix.lower() != ".csv":
        raise ValueError(
            f"Scenario difference file must be a .csv path (got '{path.suffix}'). "
            "Superstructure mode exports ';'-delimited CSV for Activity Browser."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, sep=";", index=False)
    return path


def _default_sdf_path(fg_db: str) -> Path:
    """Return a default SDF path under ``export/scenario_diff_files/`` of the calling project.

    The "calling project" directory is resolved the same way regardless of the subfolder: under
    Jupyter/IPython, cwd is already the notebook's directory, so it is used directly -- the call
    stack there runs through real IPython files (e.g. interactiveshell.py) that would otherwise
    be mistaken for the caller. Otherwise, resolves to the directory of the first stack frame
    that is neither part of this package nor an installed dependency (site-packages/
    dist-packages), falling back to cwd if none is found. The filename is
    ``{fg_db}_scenario_difference_file.csv``; ``export_scenario_difference_file`` creates the
    ``export/scenario_diff_files/`` folders if they don't exist yet.
    """
    filename = f"{fg_db}_scenario_difference_file.csv"
    subfolder = Path("export") / "scenario diff files"

    if "ipykernel" in sys.modules:
        return Path.cwd() / subfolder / filename

    package_root = Path(__file__).resolve().parents[1]

    for frame_info in inspect.stack():
        candidate = frame_info.filename
        if not candidate or candidate.startswith("<"):
            continue
        try:
            resolved = Path(candidate).resolve()
        except (OSError, ValueError):
            continue
        if package_root in resolved.parents:
            continue  # frame belongs to this package
        if "site-packages" in resolved.parts or "dist-packages" in resolved.parts:
            continue  # frame belongs to an installed dependency, not the caller
        if resolved.exists():
            return resolved.parent / subfolder / filename

    return Path.cwd() / subfolder / filename
