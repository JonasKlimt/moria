"""Match parameters to activities and exchanges and modify exchange amounts accordingly.

Inputs are the wurst activities, the scenario's parameter values, and the selectors in
config/parameter_mapping.yml and config/mineral_dataset_naming_convention.yml. Output is the
same activity list with modified exchanges, each annotated with a change comment.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
import time
from typing import Any, Callable

import pandas as pd

from ..utils.db_modification_utils import (
    append_parameter_change_comment,
    clear_lookup_caches,
)
from ..utils.load_utils import load_yaml
from ..utils.parameter_value_utils import resolve_parameter_value
from ..utils.profiling_utils import profile_enabled
from .handlers import PARAMETER_HANDLERS

CONFIG_DIR = Path(__file__).parent.parent / "config"
MAPPING_FILE = CONFIG_DIR / "parameter_mapping.yml"
STAGE_ALIASES = CONFIG_DIR / "mineral_dataset_naming_convention.yml"

# Separators of the name-selector syntax used in parameter_mapping.yml.
AND_SEPARATOR = " + "
OR_SEPARATOR = " | "

ParameterEntry = tuple[Any, Any | None, Any | None, bool]
# (exchange type or None, flow selector, excluded selectors, allowed top-level categories)
FlowTarget = tuple[str | None, str, list[str], list[str]]


def _load_aliases(key: str) -> dict[str, list[str]]:
    """Load one alias group from the naming-convention configuration.

    Args:
        key: Top-level key, "stage_aliases" or "material_aliases".

    Returns:
        Mapping of stage or material key to accepted aliases.
    """
    return load_yaml(STAGE_ALIASES).get(key, {})


def _load_stage_aliases() -> dict[str, list[str]]:
    """Return the stage aliases (stage key to accepted aliases) from the naming convention."""
    return _load_aliases("stage_aliases")


def _load_material_aliases() -> dict[str, list[str]]:
    """Return the material aliases (material key to accepted aliases) from the naming convention."""
    return _load_aliases("material_aliases")


def _matches_material(
    activity_name: str,
    material_name: str,
    aliases: dict[str, list[str]],
) -> bool:
    """
    Check whether an activity name matches a configured material selector.

    Args:
        activity_name (str): Name of the candidate activity.
        material_name (str): Material selector from the mapping configuration.
        aliases (dict[str, list[str]]): Material alias configuration.

    Returns:
        bool: True when the activity name matches the material selector.
    """
    material_key = material_name.lower()
    if material_key == "all":
        return True

    # Leading space lets word-start aliases such as " Al " match a name that starts with "Al ".
    activity_lower = f" {activity_name.lower()}"
    material_aliases = aliases.get(material_key, [material_name])
    return any(alias.lower() in activity_lower for alias in material_aliases)


@lru_cache(maxsize=None)
def _parse_name_expression(expression: str) -> tuple[tuple[str, ...], ...]:
    """
    Parse a name selector into AND-groups of OR-alternatives.

    " + " separates AND-groups and " | " separates alternatives within a group, so
    "a | b + c" means (a OR b) AND c. A "+" without surrounding spaces (e.g. "[P+R]")
    is part of a term. A selector without separators yields one single-term group.

    Args:
        expression (str): Selector string from the mapping configuration.

    Returns:
        tuple[tuple[str, ...], ...]: Lowercased terms, grouped as AND-groups of
            OR-alternatives.
    """
    return tuple(
        tuple(term for term in group.split(OR_SEPARATOR) if term)
        for group in expression.lower().split(AND_SEPARATOR)
    )


def _matches_expression(
    name_lower: str,
    expression: str,
    term_matcher: Callable[[str, str], bool],
) -> bool:
    """
    Check whether a name satisfies a parsed name selector.

    Args:
        name_lower (str): Lowercased activity or exchange name.
        expression (str): Selector string from the mapping configuration.
        term_matcher (Callable[[str, str], bool]): Called as term_matcher(name_lower, term)
            to test a single term.

    Returns:
        bool: True when every AND-group has at least one matching alternative.
    """
    return all(
        any(term_matcher(name_lower, term) for term in group)
        for group in _parse_name_expression(expression)
    )


def _contains_term(name_lower: str, term: str) -> bool:
    """
    Check whether a lowercased term is a substring of a lowercased name.

    Args:
        name_lower (str): Lowercased activity or exchange name.
        term (str): Lowercased selector term.

    Returns:
        bool: True when the term is contained in the name.
    """
    return term in name_lower


def _flat_lower_aliases(aliases: dict[str, list[str]]) -> list[str]:
    """Return all aliases of an alias group as one lowercase list."""
    return [alias.lower() for alias_list in aliases.values() for alias in alias_list]


def _contains_any(name_lower: str, terms: list[str]) -> bool:
    """Return True when any of the lowercase terms is a substring of the lowercase name."""
    return any(term in name_lower for term in terms)


def _matches_stage(
    activity_name: str,
    stage_name: str,
    aliases: dict[str, list[str]],
) -> bool:
    """
    Check whether an activity name matches a stage selector.

    The selector may combine terms with " + " (AND) and " | " (OR). A term that is a
    configured stage key matches any of its aliases; any other term is matched
    literally against the activity name.

    Args:
        activity_name (str): Name of the candidate activity.
        stage_name (str): Stage selector from the mapping configuration.
        aliases (dict[str, list[str]]): Stage alias configuration.

    Returns:
        bool: True when the activity name matches the stage selector.
    """
    activity_lower = activity_name.lower()
    stage_key = stage_name.lower()

    # If stage is "all", match when activity name contains any configured stage alias.
    if stage_key == "all":
        return _contains_any(activity_lower, _flat_lower_aliases(aliases))

    def _matches_stage_term(name_lower: str, term: str) -> bool:
        if term in aliases:
            return any(alias.lower() in name_lower for alias in aliases[term])
        return term in name_lower

    return _matches_expression(activity_lower, stage_key, _matches_stage_term)


def _matches_flow(exchange_name: str, flow_name: str) -> bool:
    """
    Check whether an exchange matches a flow selector.

    Args:
        exchange_name (str): Name of the exchange flow.
        flow_name (str): Flow selector from the mapping configuration, optionally
            combining terms with " + " (AND) and " | " (OR).

    Returns:
        bool: True when the flow selector is "all" or matches the exchange name.
    """
    return flow_name.lower() == "all" or _matches_expression(
        exchange_name.lower(), flow_name, _contains_term
    )


def _matches_any_exclusion(exchange_name: str, excluded_names: list[str]) -> bool:
    """
    Check whether an exchange matches any exclusion selector.

    Args:
        exchange_name (str): Name of the exchange flow (pre-lowercased).
        excluded_names (list[str]): Pre-lowercased exclusion selectors from the mapping
            configuration, optionally combining terms with " + " (AND) and " | " (OR).

    Returns:
        bool: True when any exclusion selector matches the exchange name.
    """
    return any(_matches_expression(exchange_name, excl, _contains_term) for excl in excluded_names)


def _as_list(value: Any) -> list[Any]:
    """
    Normalize a value to list form.

    Args:
        value (Any): Input value that may be None, scalar, or list.

    Returns:
        list[Any]: Empty list for None, original list for list input, or one-item
            list for scalar input.
    """
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _extract_flow_targets(flow_spec: dict[str, Any]) -> list[FlowTarget]:
    """Extract flow targets from a flow specification.

    Supports both schemas:
    - Legacy: names_included at flow level (no typed block).
    - Exchange-type grouped: technosphere/biosphere/production blocks with names_included,
      names_excluded and categories_included.

    Args:
        flow_spec (dict[str, Any]): Flow mapping entry from parameter_mapping.yml.

    Returns:
        list[FlowTarget]: Resolved flow targets. Each tuple contains the exchange type (None for
            untyped), the included flow name selector, a pre-lowercased list of excluded name
            selectors and a pre-lowercased list of allowed top-level categories (empty for any).
    """
    targets: list[FlowTarget] = []

    for exchange_type in ("technosphere", "biosphere", "production"):
        type_spec = flow_spec.get(exchange_type)
        if type_spec is None:
            continue

        if isinstance(type_spec, dict):
            type_names = _as_list(type_spec.get("names_included"))
            excluded_names = [str(e).lower() for e in _as_list(type_spec.get("names_excluded"))]
            categories = [str(c).lower() for c in _as_list(type_spec.get("categories_included"))]
        else:
            # Allow shorthand like: technosphere: "all" or ["diesel", "electricity"]
            type_names = _as_list(type_spec)
            excluded_names = []
            categories = []

        targets.extend(
            (exchange_type, str(name), excluded_names, categories) for name in type_names
        )

    # Legacy mapping format: names_included at flow level (no typed block).
    if not targets:
        flow_names = _as_list(flow_spec.get("names_included"))
        targets.extend((None, str(name), [], []) for name in flow_names)

    return targets


def _matches_categories(exchange: dict[str, Any], categories: list[str]) -> bool:
    """Return True when no category filter is set or the exchange's top-level category is allowed.

    Args:
        exchange: Exchange to check.
        categories: Pre-lowercased allowed top-level categories, e.g. ["natural resource"].
    """
    if not categories:
        return True
    exchange_categories = exchange.get("categories") or ()
    return bool(exchange_categories) and str(exchange_categories[0]).lower() in categories


def _parse_parameter_entry(parameter_entry: Any) -> ParameterEntry:
    """
    Parse a parameter entry into scenario value, default value, location and delta flag.

    Args:
        parameter_entry (Any): Either a scalar value or a dict containing
            "value", optional "default", optional "location", and optional
            "relative_to_default" (True for Excel input, where the value is applied as
            the difference to the default).

    Returns:
        Scenario value, default value, location, and whether the value is defined relative
        to the default. Location is None when not provided, or NaN when the Excel cell was
        empty.
    """
    if isinstance(parameter_entry, dict):
        return (
            parameter_entry.get("value"),
            parameter_entry.get("default"),
            parameter_entry.get("location"),
            bool(parameter_entry.get("relative_to_default", False)),
        )
    return parameter_entry, None, None, False


def _iter_parameter_entries(parameter_entry: Any) -> list[ParameterEntry]:
    """Normalize one or many parameter entries to a list of parsed tuples."""
    if isinstance(parameter_entry, list):
        return [_parse_parameter_entry(entry) for entry in parameter_entry]
    if parameter_entry is None:
        return []
    return [_parse_parameter_entry(parameter_entry)]


def _matches_location(activity_location: Any, parameter_location: Any) -> bool:
    """
    Check whether an activity location matches a parameter location filter.

    Args:
        activity_location (Any): Location string of the candidate activity.
        parameter_location (Any): Location filter from the extracted parameter.
            NaN, None, empty string, or the string "global" (case-insensitive)
            all mean the parameter applies to every location.

    Returns:
        bool: True when the parameter should be applied to the activity.
    """
    if parameter_location is None:
        return True
    try:
        if pd.isna(parameter_location):
            return True
    except (TypeError, ValueError):
        pass
    if isinstance(parameter_location, (list, tuple, set)):
        return activity_location in parameter_location
    if not parameter_location or str(parameter_location).strip().lower() == "global":
        return True
    return activity_location == parameter_location


def _apply_parameter_handlers(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_name: str,
    parameter_value: Any,
    parameter_default_value: Any | None,
    bg_db: str,
    value_note: str = "",
) -> None:
    """
    Apply the parameter-specific handler to one exchange.

    Args:
        activity (dict[str, Any]): Activity dictionary, modified in place.
        exchange (dict[str, Any]): Exchange dictionary, modified in place.
        activities (list[dict[str, Any]]): Full list of activities.
        parameter_name (str): The name of the parameter to apply.
        parameter_value (Any): Value passed to the handler (the delta to the default for
            non-ore-grade Excel parameters).
        parameter_default_value (Any | None): Default parameter value from Excel.
        bg_db (str): Background database name.
        value_note (str): Optional note on how the applied value was derived, added to
            the exchange comment.

    Returns:
        None: Modifications are made in place.

    Raises:
        ValueError: If no handler function is defined for the given parameter name.
    """
    if parameter_name not in PARAMETER_HANDLERS:
        raise ValueError(f"No handler function defined for parameter: {parameter_name}")

    original_amount = exchange.get("amount", 0)
    handler = PARAMETER_HANDLERS[parameter_name]
    handler(
        activity,
        exchange,
        activities,
        parameter_value,
        bg_db,
        parameter_default_value=parameter_default_value,
        parameter_name=parameter_name,
    )
    append_parameter_change_comment(exchange, parameter_name, original_amount, value_note)


def _spec_names(flow_spec: dict[str, Any], plural_key: str, singular_key: str) -> list[Any]:
    """Return the names of a flow specification given as a list or as a single value.

    Args:
        flow_spec: Flow mapping entry from parameter_mapping.yml.
        plural_key: Key holding a list (e.g. "materials").
        singular_key: Key holding one value or a list (e.g. "material").

    Returns:
        The names under the plural key, else those under the singular key, else an empty list.
    """
    return flow_spec.get(plural_key) or _as_list(flow_spec.get(singular_key) or None)


@dataclass
class _ActivityIndex:
    """Activity metadata and candidate lookups shared by all parameters of one run."""

    activities: list[dict[str, Any]]
    stage_aliases: dict[str, list[str]]
    material_aliases: dict[str, list[str]]
    names: list[str] = field(init=False)
    locations: list[Any] = field(init=False)
    # Stage selector (lowercase) -> indices of activities matching it
    stage_pools: dict[str, list[int]] = field(init=False)
    _material_cache: dict[tuple[int, str], bool] = field(default_factory=dict, init=False)
    _exchange_names: dict[int, list[str]] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        """Cache names and locations and preselect activities that contain a stage alias.

        Activities outside that set can never match a stage selector, so they are skipped in
        the heavy inner loops. Stage-specific pools of the configured stages are built once.
        """
        self.names = [activity.get("name", "") for activity in self.activities]
        self.locations = [activity.get("location") for activity in self.activities]

        stage_terms = _flat_lower_aliases(self.stage_aliases)
        stage_candidates = [
            idx for idx, name in enumerate(self.names) if _contains_any(name.lower(), stage_terms)
        ]
        self.stage_pools = {"all": stage_candidates}
        for configured_stage in self.stage_aliases:
            stage_key = configured_stage.lower()
            self.stage_pools[stage_key] = [
                idx
                for idx in stage_candidates
                if _matches_stage(self.names[idx], stage_key, self.stage_aliases)
            ]

    def _stage_pool(self, stage_name: str) -> list[int]:
        """Return the activity indices matching a stage selector, caching the result."""
        stage_key = stage_name.lower()
        if stage_key not in self.stage_pools:
            # Name expressions and literal stages can match activities without any stage
            # alias, so search all activities.
            self.stage_pools[stage_key] = [
                idx
                for idx, name in enumerate(self.names)
                if _matches_stage(name, stage_name, self.stage_aliases)
            ]
        return self.stage_pools[stage_key]

    def _matches_material(self, idx: int, material_name: str) -> bool:
        """Return whether activity idx matches a material selector, caching the result."""
        key = (idx, material_name.lower())
        if key not in self._material_cache:
            self._material_cache[key] = _matches_material(
                self.names[idx], material_name, self.material_aliases
            )
        return self._material_cache[key]

    def candidates(
        self,
        material_name: str,
        stage_name: str,
        location: Any,
        cache: dict[tuple[str, str, str], list[int]],
    ) -> list[int]:
        """Return indices of activities matching material, stage and location.

        Args:
            material_name: Material selector from the mapping.
            stage_name: Stage selector from the mapping.
            location: Location filter of the parameter entry.
            cache: Per-entry cache of earlier results, filled by this method.

        Returns:
            Matching activity indices in database order.
        """
        key = (material_name, stage_name, str(location))
        if key not in cache:
            cache[key] = [
                idx
                for idx in self._stage_pool(stage_name)
                if self._matches_material(idx, material_name)
                and _matches_location(self.locations[idx], location)
            ]
        return cache[key]

    def exchange_names(self, idx: int, count: int) -> list[str]:
        """Return the lowercase names of the first `count` exchanges of activity idx.

        Names are computed once; exchanges are only ever appended, so cached names stay valid.
        """
        names = self._exchange_names.setdefault(idx, [])
        exchanges = self.activities[idx].get("exchanges", [])
        names.extend(exch.get("name", "").lower() for exch in exchanges[len(names) : count])
        return names


@dataclass
class _RunStats:
    """Counters and optional profiling timings of one apply_parameters run."""

    profile: bool
    parameters_applied: int = 0
    modifications: int = 0
    handler_seconds: float = 0.0
    handler_calls: dict[str, int] = field(default_factory=dict)
    parameter_seconds: dict[str, float] = field(default_factory=dict)


@dataclass
class _EntryContext:
    """Inputs shared by all exchanges touched by one parameter entry."""

    parameter_name: str
    value: float
    default_value: Any | None
    bg_db: str | list[dict[str, Any]]
    value_note: str
    # (activity index, exchange index) pairs already modified by this parameter
    modified_exchanges: set[tuple[int, int]]
    stats: _RunStats
    # Parameters of one share group split the same original flow (see parameter_mapping.yml)
    share_group: str | None = None
    # (share group, activity index, exchange index) -> share of the original flow already taken
    shares_taken: dict[tuple[str, int, int], float] = field(default_factory=dict)


def _share_of_remaining(ctx: _EntryContext, exchange_key: tuple[int, int]) -> float | None:
    """Return the handler value that takes ctx.value of the ORIGINAL flow, and record it.

    Without a share group the value is used as is. Within a share group, earlier parameters
    already took part of the flow, so the value is rescaled to the remaining part. Returns None
    when the group already took the whole flow.
    """
    if ctx.share_group is None:
        return ctx.value

    key = (ctx.share_group, *exchange_key)
    taken = ctx.shares_taken.get(key, 0.0)
    remaining = 1.0 - taken
    if remaining <= 1e-12:
        return None
    ctx.shares_taken[key] = taken + ctx.value
    return min(ctx.value / remaining, 1.0)


def _apply_flow_target(
    index: _ActivityIndex,
    ctx: _EntryContext,
    candidate_indices: list[int],
    exchange_counts: list[int],
    flow_target: FlowTarget,
) -> None:
    """Apply the parameter handler to all matching exchanges of the candidate activities.

    Args:
        index: Activity index of this run.
        ctx: Parameter entry context.
        candidate_indices: Activities matching material, stage and location.
        exchange_counts: Exchange counts at the start of the entry; exchanges added later are
            not reprocessed.
        flow_target: Exchange type (None for any), lowercase flow selector, lowercase
            exclusion selectors and lowercase allowed top-level categories.
    """
    flow_type, flow_name, excluded_names, categories = flow_target
    for activity_idx in candidate_indices:
        activity = index.activities[activity_idx]
        exchanges = activity.get("exchanges", [])
        count = exchange_counts[activity_idx]
        names = index.exchange_names(activity_idx, count)

        for exchange_idx in range(count):
            exchange_key = (activity_idx, exchange_idx)
            if exchange_key in ctx.modified_exchanges:
                continue

            exchange = exchanges[exchange_idx]
            # Respect optional exchange-type constraints from mapping.
            if flow_type is not None and exchange.get("type", "") != flow_type:
                continue
            if not _matches_categories(exchange, categories):
                continue

            name = names[exchange_idx]
            if not _matches_flow(name, flow_name) or _matches_any_exclusion(name, excluded_names):
                continue

            value = _share_of_remaining(ctx, exchange_key)
            if value is None:
                continue

            handler_started = time.perf_counter() if ctx.stats.profile else 0.0
            _apply_parameter_handlers(
                activity,
                exchange,
                index.activities,
                ctx.parameter_name,
                value,
                ctx.default_value,
                ctx.bg_db,
                ctx.value_note,
            )
            if ctx.stats.profile:
                ctx.stats.handler_seconds += time.perf_counter() - handler_started
                calls = ctx.stats.handler_calls
                calls[ctx.parameter_name] = calls.get(ctx.parameter_name, 0) + 1
            ctx.modified_exchanges.add(exchange_key)
            ctx.stats.modifications += 1


def _apply_entry(
    index: _ActivityIndex,
    ctx: _EntryContext,
    flows: list[dict[str, Any]],
    location: Any,
) -> None:
    """Apply one parameter entry to every flow specification of its parameter.

    Args:
        index: Activity index of this run.
        ctx: Parameter entry context.
        flows: Flow specifications from parameter_mapping.yml.
        location: Location filter of the parameter entry.
    """
    # Snapshot exchange counts: exchanges added by earlier entries are eligible, exchanges
    # added during this pass are not reprocessed immediately.
    exchange_counts = [len(act.get("exchanges", [])) for act in index.activities]
    # Candidate activities per (material, stage, location), so flow selectors do not rescan
    candidate_cache: dict[tuple[str, str, str], list[int]] = {}

    for flow_spec in flows:
        material_names = _spec_names(flow_spec, "materials", "material")
        stage_names = _spec_names(flow_spec, "stages", "stage")
        flow_targets = [
            (flow_type, name.lower(), excluded, categories)
            for flow_type, name, excluded, categories in _extract_flow_targets(flow_spec)
        ]

        for material_name in material_names:
            for stage_name in stage_names:
                candidates = index.candidates(
                    str(material_name), str(stage_name), location, candidate_cache
                )
                for flow_target in flow_targets:
                    _apply_flow_target(index, ctx, candidates, exchange_counts, flow_target)


def _describe_value(
    scenario_value: Any, default_value: Any, applied_value: float, relative_to_default: bool
) -> str:
    """Return the comment note on how the applied value was derived ("" when unchanged)."""
    if not relative_to_default or applied_value == scenario_value:
        return ""
    default = 0 if pd.isna(default_value) else default_value
    return (
        f" (scenario value {scenario_value}, default {default}, "
        f"applied value {applied_value:.6g})"
    )


def _print_profile(stats: _RunStats) -> None:
    """Print per-parameter timings of a run, slowest first."""
    print("Profiling (LCI_MODEL_PROFILE=1):")
    slowest_first = sorted(stats.parameter_seconds.items(), key=lambda item: item[1], reverse=True)
    for name, seconds in slowest_first:
        print(f"  - {name}: {seconds:.3f}s ({stats.handler_calls.get(name, 0)} handler calls)")
    print(f"  - Total handler time: {stats.handler_seconds:.3f}s")


def apply_parameters(
    activities: list[dict[str, Any]],
    parameter_values: dict[str, Any],
    bg_db: str | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Apply parameter mappings from YAML to activity exchanges.

    Args:
        activities: List of activity dictionaries, modified in place.
        parameter_values: Parameter values for the active scenario. Supports both direct
            scalar values and dictionaries with "value"/"default".
        bg_db: Background database name or wurst list.

    Returns:
        Modified list of activity dictionaries.

    Raises:
        ValueError: If a mapped parameter has no registered handler.
    """
    print(
        "\n"
        "Transforming activities by applying parameters...\n"
        "-------------------------------------------------"
    )

    # Drop lookup caches from earlier runs so they do not pin previous scenario databases.
    clear_lookup_caches()

    mapping: dict[str, Any] = load_yaml(MAPPING_FILE)
    start_time = time.time()
    stats = _RunStats(profile=profile_enabled())
    index = _ActivityIndex(activities, _load_stage_aliases(), _load_material_aliases())
    setup_time = time.time() - start_time
    # Shares of the original flows taken per share group, across parameters of this run
    shares_taken: dict[tuple[str, int, int], float] = {}

    for parameter_name, parameter_data in mapping.get("parameters", {}).items():
        parameter_started = time.perf_counter() if stats.profile else 0.0
        # Prevent duplicate updates of the same exchange across all entries of one parameter
        # (e.g., overlapping location lists).
        modified_exchanges: set[tuple[int, int]] = set()

        for scenario_value, default_value, location, relative in _iter_parameter_entries(
            parameter_values.get(parameter_name)
        ):
            # Excel values are applied as the delta to the default already in the inventories.
            # Skip inactive values (blank, zero, or not above the default) for this scenario.
            applied_value = resolve_parameter_value(
                parameter_name, scenario_value, default_value, relative
            )
            if applied_value is None:
                continue

            stats.parameters_applied += 1
            ctx = _EntryContext(
                parameter_name=parameter_name,
                value=applied_value,
                default_value=default_value,
                bg_db=bg_db,
                value_note=_describe_value(scenario_value, default_value, applied_value, relative),
                modified_exchanges=modified_exchanges,
                stats=stats,
                share_group=parameter_data.get("share_group"),
                shares_taken=shares_taken,
            )
            _apply_entry(index, ctx, parameter_data.get("flows", []), location)

        if stats.profile:
            stats.parameter_seconds[parameter_name] = time.perf_counter() - parameter_started

    total_time = time.time() - start_time
    print(
        f"Applied {stats.parameters_applied} parameters with {stats.modifications} "
        "modifications made."
    )
    print(
        f"Parametrization completed in {total_time:.2f}s "
        f"(setup: {setup_time:.4f}s, processing: {total_time - setup_time:.2f}s)"
    )

    if stats.profile:
        _print_profile(stats)

    return activities
