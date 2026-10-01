"""Utility functions for modifying wurst-format LCI databases."""

from typing import Any, Dict, List
import bw2data as bd

from simpl_minerals.extract import extract_additional_lcis

# Caches keyed on id() of an in-memory list store (source, value) entries and are read
# through _cache_get, which verifies the source is still the same object. CPython reuses
# ids of garbage-collected lists (e.g. per-scenario database copies), so an id alone
# could hand back dicts belonging to a dead database.

# Cache to avoid repeatedly scanning the background database for the same lookup
_PROVIDER_CACHE = {}
# Cache background database content as a list to prevent re-instantiation and full iteration
_BG_DATASETS_CACHE = {}
# Cache prebuilt provider indexes per background DB key for fast lookups
_BG_PROVIDER_INDEX_CACHE = {}
# Cache producer lookups for additional inventories to avoid repeated ws.get_one scans
_ADDITIONAL_PRODUCER_INDEX_CACHE = {}
# Cache whether a background source can resolve specific product/producer lookups
_BG_CAPABILITY_CACHE = {}
# Cache biosphere flow template indexes per wurst activities-list identity and size
_BIOSPHERE_FLOW_TEMPLATE_CACHE = {}


def clear_lookup_caches() -> None:
    """Clear per-run lookup caches so references to previous databases are released.

    The Brightway dataset cache (_BG_DATASETS_CACHE) is keyed by database name and kept,
    since re-reading a background database is expensive and its content does not change
    within a session.
    """
    for cache in (
        _PROVIDER_CACHE,
        _BG_PROVIDER_INDEX_CACHE,
        _ADDITIONAL_PRODUCER_INDEX_CACHE,
        _BG_CAPABILITY_CACHE,
        _BIOSPHERE_FLOW_TEMPLATE_CACHE,
    ):
        cache.clear()


def _bg_cache_key(bg_db: Any) -> Any:
    """Return a stable cache key for background capability checks."""
    return id(bg_db) if isinstance(bg_db, list) else bg_db


def _cache_get(cache: dict, key: Any, source: Any) -> Any:
    """Return the cached value for key if it was stored for this source, else None.

    Lists are compared by identity (their id may be reused after garbage collection);
    other sources such as Brightway database names are compared by equality.
    """
    entry = cache.get(key)
    if entry is None:
        return None
    cached_source, value = entry
    same = cached_source is source if isinstance(source, list) else cached_source == source
    return value if same else None


def _cache_set(cache: dict, key: Any, source: Any, value: Any) -> None:
    """Store value under key together with the source it was derived from."""
    cache[key] = (source, value)


def _bg_can_supply_producer_name(bg_db: Any, producer_name: str) -> bool:
    """Return whether bg_db appears to contain a producer matching producer_name."""
    key = (_bg_cache_key(bg_db), f"producer::{producer_name}")
    cached = _cache_get(_BG_CAPABILITY_CACHE, key, bg_db)
    if cached is not None:
        return cached

    # For named Brightway DBs keep behavior of trying lookup directly.
    if isinstance(bg_db, str):
        _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, True)
        return True

    needle = producer_name.lower()
    can_supply = any(needle in str(ds.get("name", "")).lower() for ds in bg_db)
    _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, can_supply)
    return can_supply


def _set_bg_producer_capability(bg_db: Any, producer_name: str, value: bool) -> None:
    """Update cached producer capability for a background source."""
    key = (_bg_cache_key(bg_db), f"producer::{producer_name}")
    _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, value)


def _bg_can_supply_product_name(bg_db: Any, product_name: str) -> bool:
    """Return whether bg_db appears to contain a provider with product_name."""
    key = (_bg_cache_key(bg_db), f"product::{product_name}")
    cached = _cache_get(_BG_CAPABILITY_CACHE, key, bg_db)
    if cached is not None:
        return cached

    # For named Brightway DBs keep behavior of trying lookup directly.
    if isinstance(bg_db, str):
        _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, True)
        return True

    needle = product_name.lower()
    can_supply = any(needle == str(ds.get("reference product", "")).lower() for ds in bg_db)
    _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, can_supply)
    return can_supply


def _set_bg_product_capability(bg_db: Any, product_name: str, value: bool) -> None:
    """Update cached product capability for a background source."""
    key = (_bg_cache_key(bg_db), f"product::{product_name}")
    _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, value)


def _get_additional_producer_index(database: List[Dict]) -> dict[tuple[str, str, str], Dict]:
    """Build or return cached producer index for additional inventory lookups."""
    cache_key = (id(database), len(database))
    cached = _cache_get(_ADDITIONAL_PRODUCER_INDEX_CACHE, cache_key, database)
    if cached is not None:
        return cached

    index: dict[tuple[str, str, str], Dict] = {}
    for ds in database:
        name = ds.get("name")
        product = ds.get("reference product")
        location = ds.get("location")
        if not (isinstance(name, str) and isinstance(product, str) and isinstance(location, str)):
            continue
        index.setdefault((name, product, location), ds)

    _cache_set(_ADDITIONAL_PRODUCER_INDEX_CACHE, cache_key, database, index)
    return index


def _get_bg_datasets(bg_db):
    """Return cached list of background datasets to avoid repeated Database iteration.

    Accepts either a Brightway database name (str) or an already-extracted
    wurst list of activity dictionaries. Lists are returned as-is without
    caching because they are already in memory.
    """
    if isinstance(bg_db, list):
        return bg_db
    if bg_db not in _BG_DATASETS_CACHE:
        _BG_DATASETS_CACHE[bg_db] = list(bd.Database(bg_db))
    return _BG_DATASETS_CACHE[bg_db]


def _get_provider_indexes(bg_db_key: Any, datasets: List[Dict]) -> tuple[dict, dict]:
    """Return cached provider indexes for fast product/location and name/location queries."""
    cached = _cache_get(_BG_PROVIDER_INDEX_CACHE, bg_db_key, datasets)
    if cached is not None:
        return cached

    # (reference product, location) -> (market_provider, any_provider)
    by_product_location: dict[tuple[str, str], tuple[Dict | None, Dict | None]] = {}
    # location -> list of datasets, used for producer name substring matching
    by_location: dict[str, list[Dict]] = {}

    for ds in datasets:
        location = ds.get("location")
        if not isinstance(location, str):
            continue

        by_location.setdefault(location, []).append(ds)

        product = ds.get("reference product")
        if not isinstance(product, str):
            continue

        key = (product, location)
        current_market, current_any = by_product_location.get(key, (None, None))

        if current_any is None:
            current_any = ds
        if current_market is None and "market" in ds.get("name", "").lower():
            current_market = ds

        by_product_location[key] = (current_market, current_any)

    _cache_set(_BG_PROVIDER_INDEX_CACHE, bg_db_key, datasets, (by_product_location, by_location))
    return by_product_location, by_location


def scale_exchange_amount(exchange: Dict, factor: float) -> tuple[float, float]:
    """Scale an exchange amount by a factor and return (original_amount, new_amount)."""
    original_amount = exchange.get("amount", 0)
    new_amount = original_amount * factor
    exchange["amount"] = new_amount
    return original_amount, new_amount


def _add_parameter_comment(exchange: Dict, amount: float, parameter_name: str) -> None:
    """Attach a standardized parameter-change comment to a newly created exchange."""
    sign = "+" if amount >= 0 else "-"
    formatted_change = f"{amount:.6g}"
    unit = exchange.get("unit")
    exchange["comment"] = (
        f"Applying the parameter \"{parameter_name}\" added this flow "
        f"with {sign}{formatted_change} {unit}."
    )


def append_parameter_change_comment(
    exchange: Dict,
    parameter_name: str,
    original_amount: Any,
    value_note: str = "",
) -> None:
    """
    Append a human-readable change note to an exchange comment field.

    Args:
        exchange (Dict): Exchange dictionary to annotate.
        parameter_name (str): Name of the applied parameter.
        original_amount (Any): Exchange amount before modification.
        value_note (str): Optional note on how the applied value was derived.
    """
    original = float(original_amount)
    updated = float(exchange.get("amount", original_amount))

    change = updated - original

    formatted_change = f"{change:.6g}"
    unit = exchange.get("unit", "")
    comment_line = (
        f"Applying the parameter \"{parameter_name}\" changed this flow "
        f"by {formatted_change} {unit}."
        f"{value_note}"
    )

    existing_comment = exchange.get("comment", "")
    if existing_comment is None:
        existing_comment = ""
    existing_comment = str(existing_comment)

    if existing_comment and not existing_comment.endswith("\n"):
        existing_comment += "\n"

    exchange["comment"] = f"{existing_comment}{comment_line}\n"


def scale_and_comment_exchange(exchange: Dict, factor: float, parameter_name: str) -> None:
    """
    Scale an exchange amount by a factor and record the change in its comment.

    Args:
        exchange (Dict): Exchange dictionary, modified in place.
        factor (float): Multiplier applied to the exchange amount.
        parameter_name (str): Name of the parameter responsible for the change.
    """
    original_amount, _ = scale_exchange_amount(exchange, factor)
    append_parameter_change_comment(exchange, parameter_name, original_amount)


def get_production_amount(activity: Dict, default: float = 1.0) -> float:
    """
    Return the amount of the activity's production exchange.

    Args:
        activity (Dict): Activity dict containing exchanges.
        default (float): Amount returned when no production exchange exists.

    Returns:
        float: Production exchange amount, or default when none is found.
    """
    for exch in activity.get("exchanges", []):
        if exch.get("type") == "production":
            return exch.get("amount", default)
    return default


def find_exchange_by_name(
    activity: Dict, name_part: str, exchange_type: str = "technosphere"
) -> Dict | None:
    """
    Find the first exchange of a type whose name contains a substring (case-insensitive).

    Args:
        activity (Dict): Activity dict containing exchanges.
        name_part (str): Substring to look for in the exchange name.
        exchange_type (str): Exchange type to consider.

    Returns:
        Dict | None: The first matching exchange, or None if not found.
    """
    needle = name_part.lower()
    return next(
        (
            exch
            for exch in activity.get("exchanges", [])
            if exch.get("type") == exchange_type and needle in exch.get("name", "").lower()
        ),
        None,
    )


def find_supplying_activity(activities: List[Dict], exchange: Dict) -> Dict | None:
    """
    Find the activity in a wurst database that supplies a technosphere exchange.

    The exchange's "input" (database, code) key is used first; if it does not resolve,
    the activity is matched by name, reference product and location.

    Args:
        activities (List[Dict]): The complete wurst database.
        exchange (Dict): Technosphere exchange whose supplier is searched.

    Returns:
        Dict | None: The supplying activity, or None if not found.
    """
    input_key = exchange.get("input")
    if input_key:
        for act in activities:
            if (act.get("database"), act.get("code")) == tuple(input_key):
                return act

    product = exchange.get("product") or exchange.get("reference product")
    for act in activities:
        if (
            act.get("name") == exchange.get("name")
            and act.get("location") == exchange.get("location")
            and (product is None or act.get("reference product") == product)
        ):
            return act
    return None


def add_exchange_to_activity(
    database: List[Dict],
    activity: Dict,
    producer_activity_name: str,
    producer_reference_product: str,
    producer_location: str,
    amount: float,
    parameter_name: str,
) -> None:
    """
    Add an exchange to an activity by finding a producer activity
    by name, reference product, and location from the additional imported inventories.

    Args:
        database (List[Dict]): The database to search for the producer activity.
        activity (Dict): The activity to which the exchange should be added.
        producer_activity_name (str): The name of the producer activity to link.
        producer_reference_product (str): The reference product of the producer activity.
        producer_location (str): The location of the producer activity.
        amount (float): The amount of the exchange.
        parameter_name (str): Name of the parameter responsible for creating this exchange.
    Returns:
        None (modifies activity in place).
    Raises:
        ValueError: If the producer activity is not found in the database.
    """
    producer_index = _get_additional_producer_index(database)
    producer = producer_index.get(
        (producer_activity_name, producer_reference_product, producer_location)
    )
    
    # Raise error if producer not found
    if producer is None:
        raise ValueError(
            f"Producer activity not found in database: "
            f"name='{producer_activity_name}', "
            f"reference product='{producer_reference_product}', "
            f"location='{producer_location}'"
        )

    # Create exchange from producer
    exchange = {
        "name": producer.get("name"),
        "product": producer.get("reference product"),
        "amount": amount,
        "unit": producer.get("unit"),
        "location": producer.get("location"),
        "type": "technosphere",
        "database": producer.get("database"),
        # "code": producer.get("code"),
        # "input": (producer.get("database"), producer.get("code"))
    }

    _add_parameter_comment(exchange, amount, parameter_name)

    # Add exchange to activity
    activity.setdefault("exchanges", []).append(exchange)


def add_exchange_from_background(
    bg_db: str | list[dict[str, Any]],
    activity: Dict,
    exchange: Dict,
    *,
    parameter_name: str,
    product_names: str | List[str] | None = None,
    producer_names: str | List[str] | None = None,
    amount: float = 0,
    default_location: str | List[str] | None = None,
    provider_cache: Dict | None = None,
) -> None:
    """
    Add a technosphere exchange pointing to a market for the given product(s)
    or producer(s) in the background DB.


    Args:
        bg_db (str | list[dict[str, Any]]): Background database name or a wurst list.
        activity (Dict): The activity to add the exchange to.
        exchange (Dict): The exchange to which the new exchange is related.
        product_names (str | List[str] | None): The name(s) of the product(s)
            for the new exchange.
        producer_names (str | List[str] | None): The name(s) of the
            producer(s) for the new exchange.
        amount (float): The amount for the new exchange.
        provider_cache (Dict | None): Optional cache to reuse provider
            lookups and avoid repeated DB scans.
        parameter_name (str): Name of the parameter responsible for creating this exchange.
    Returns:
        Dict: The newly created exchange dictionary (also appended to the activity).
    Raises:
        ValueError: If no provider is found or if neither product_names
            nor producer_names is provided.
    """
    
    if not product_names and not producer_names:
        raise ValueError("Either product_names or producer_names must be provided")

    cache = provider_cache if provider_cache is not None else _PROVIDER_CACHE
    datasets = _get_bg_datasets(bg_db)
    
    # Convert single names to list for uniform handling
    if isinstance(product_names, str):
        product_names = [product_names]
    if isinstance(producer_names, str):
        producer_names = [producer_names]

    location_priority: List[str] = []
    act_loc = activity.get("location")
    if act_loc:
        location_priority.append(act_loc)
    exch_loc = exchange.get("location")
    if exch_loc:
        location_priority.append(exch_loc)
    location_priority.extend(["World", "GLO", "RoW"])
    if isinstance(default_location, str):
        location_priority.append(default_location)
    elif default_location:
        location_priority.extend(default_location)
    # Deduplicate while preserving order to keep cache keys stable
    seen = set()
    location_priority = [loc for loc in location_priority if not (loc in seen or seen.add(loc))]

    # Lists are not hashable so use object identity as the key component when
    # bg_db is already an in-memory wurst dataset list.
    bg_db_key = id(bg_db) if isinstance(bg_db, list) else bg_db
    cache_key = (
        bg_db_key,
        tuple(product_names) if product_names else None,
        tuple(producer_names) if producer_names else None,
        tuple(location_priority),
    )

    provider = _cache_get(cache, cache_key, bg_db)

    # Fast-path: cached provider lookup avoids rebuilding/reading indexes.
    if provider is None:
        # Build and cache per-database indexes once to avoid repeated full scans.
        by_product_location, by_location = _get_provider_indexes(bg_db_key, datasets)

        # Try product names first
        if product_names:
            for product_name in product_names:
                # First pass: prefer market datasets at priority locations.
                for loc in location_priority:
                    market_provider, _ = by_product_location.get((product_name, loc), (None, None))
                    if market_provider is not None:
                        provider = market_provider
                        break

                # Second pass: accept any provider at priority locations.
                if provider is None:
                    for loc in location_priority:
                        _, any_provider = by_product_location.get((product_name, loc), (None, None))
                        if any_provider is not None:
                            provider = any_provider
                            break

                if provider is not None:
                    break

        # Try producer names if no product found
        if provider is None and producer_names:
            for producer_name in producer_names:
                needle = producer_name.lower()

                # First pass: prefer market datasets at priority locations.
                for loc in location_priority:
                    for ds in by_location.get(loc, []):
                        dataset_name = ds.get("name", "")
                        if needle in dataset_name.lower() and "market" in dataset_name.lower():
                            provider = ds
                            break
                    if provider is not None:
                        break
                if provider is not None:
                    break

                # Second pass: accept any provider at priority locations.
                for loc in location_priority:
                    for ds in by_location.get(loc, []):
                        if needle in ds.get("name", "").lower():
                            provider = ds
                            break
                    if provider is not None:
                        break

                if provider is not None:
                    break

    if provider is None:
        search_info = []
        if product_names:
            search_info.append(f"products: {product_names}")
        if producer_names:
            search_info.append(f"producers: {producer_names}")
        raise ValueError(
            f"No provider found in background DB '{bg_db}' for any of the {', '.join(search_info)}"
        )

    _cache_set(cache, cache_key, bg_db, provider)

    new_exchange = {
        "name": provider.get("name"),
        "product": provider.get("reference product"),
        "location": provider.get("location"),
        "amount": amount,
        "unit": provider.get("unit"),
        "type": "technosphere",
        "input": (provider.get("database"), provider.get("code")),
        "database": provider.get("database"),
    }

    _add_parameter_comment(new_exchange, amount, parameter_name)

    activity.setdefault("exchanges", []).append(new_exchange)

    return new_exchange


def add_exchange_from_background_or_additional(
    *,
    bg_db: str | list[dict[str, Any]],
    activity: Dict,
    exchange: Dict,
    activities: List[Dict],
    amount: float,
    parameter_name: str,
    product_name: str,
    producer_name: str,
    location: str,
) -> None:
    """Try adding from background first, otherwise fallback to additional inventories.

    If a technosphere exchange whose name contains producer_name already exists in
    the activity, the amount is added to that exchange and the comment is updated
    instead of creating a duplicate.
    """
    # Merge into an existing exchange rather than creating a duplicate.
    needle = producer_name.lower()
    existing = next(
        (
            exch for exch in activity.get("exchanges", [])
            if exch.get("type") == "technosphere"
            and needle in exch.get("name", "").lower()
        ),
        None,
    )
    if existing is not None:
        existing["amount"] = existing.get("amount", 0) + amount
        _add_parameter_comment(existing, amount, parameter_name)
        return

    # No matching exchange found — use the standard pipeline.
    can_try_bg = _bg_can_supply_producer_name(bg_db, producer_name)

    if can_try_bg:
        try:
            add_exchange_from_background(
                bg_db=bg_db,
                activity=activity,
                exchange=exchange,
                producer_names=producer_name,
                amount=amount,
                default_location=location,
                parameter_name=parameter_name,
            )
            return
        except ValueError:
            _set_bg_producer_capability(bg_db, producer_name, False)

    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name=producer_name,
        producer_reference_product=product_name,
        producer_location=location,
        amount=amount,
        parameter_name=parameter_name,
    )


def _get_biosphere_flow_template_index(
    activities: List[Dict],
) -> tuple[dict[tuple[str, tuple], Dict], dict[tuple[str, str], Dict]]:
    """Build or return cached biosphere flow indexes for template lookups.

    Indexes existing biosphere exchanges across the wurst database, both by
    exact (name, categories) and by (name, top-level compartment), so a new
    exchange can be linked by cloning a real flow's unit/input/database.
    """
    cache_key = (id(activities), len(activities))
    cached = _cache_get(_BIOSPHERE_FLOW_TEMPLATE_CACHE, cache_key, activities)
    if cached is not None:
        return cached

    index_exact: dict[tuple[str, tuple], Dict] = {}
    index_by_compartment: dict[tuple[str, str], Dict] = {}
    for act in activities:
        for exch in act.get("exchanges", []):
            if exch.get("type") != "biosphere":
                continue
            name = exch.get("name")
            categories = exch.get("categories")
            if not isinstance(name, str) or not categories:
                continue
            categories = tuple(categories)
            index_exact.setdefault((name, categories), exch)
            index_by_compartment.setdefault((name, categories[0]), exch)

    result = (index_exact, index_by_compartment)
    _cache_set(_BIOSPHERE_FLOW_TEMPLATE_CACHE, cache_key, activities, result)
    return result


def add_biosphere_exchange(
    activities: List[Dict],
    activity: Dict,
    name: str,
    categories: tuple,
    amount: float,
    parameter_name: str,
) -> Dict:
    """
    Add a biosphere exchange to an activity, cloning its unit/input/database
    from an existing matching biosphere flow found anywhere in the wurst
    database.

    An exact (name, categories) match is preferred; if none exists, the first
    flow with the same name and top-level compartment (categories[0]) is used
    instead, and the new exchange's categories follow that template so
    input/code and categories always stay consistent.

    Args:
        activities (List[Dict]): The complete wurst database to search for a template flow.
        activity (Dict): The activity to which the exchange should be added.
        name (str): Name of the biosphere flow to add (e.g., "Carbon dioxide, fossil").
        categories (tuple): Preferred categories for the new exchange (e.g., ("air",)).
        amount (float): The amount of the exchange.
        parameter_name (str): Name of the parameter responsible for creating this exchange.
    Returns:
        Dict: The newly created exchange dictionary (also appended to the activity).
    Raises:
        ValueError: If no matching biosphere flow exists anywhere in activities.
    """
    index_exact, index_by_compartment = _get_biosphere_flow_template_index(activities)
    template = index_exact.get((name, categories)) or index_by_compartment.get(
        (name, categories[0])
    )

    if template is None:
        raise ValueError(
            f"No existing biosphere flow found in the database for "
            f"name='{name}', compartment='{categories[0]}'; cannot create a linked exchange."
        )

    new_exchange = {
        "name": template.get("name"),
        "categories": template.get("categories"),
        "amount": amount,
        "unit": template.get("unit"),
        "type": "biosphere",
        "input": template.get("input"),
        "database": template.get("database"),
    }

    _add_parameter_comment(new_exchange, amount, parameter_name)

    activity.setdefault("exchanges", []).append(new_exchange)

    return new_exchange


def find_electricity_exchange(activity: Dict) -> Dict | None:
    """Find an existing electricity exchange in an activity by voltage priority.

    Priority order: high voltage > medium voltage > low voltage.

    Args:
        activity (Dict): Activity dict containing exchanges.

    Returns:
        Dict | None: The matching exchange or None if not found.
    """
    exchanges = activity.get("exchanges", [])

    def _find_by_voltage(voltage: str) -> Dict | None:
        for exch in exchanges:
            if exch.get("type") == "technosphere" and voltage in exch.get("name", "").lower():
                return exch
        return None

    return (
        _find_by_voltage("high voltage")
        or _find_by_voltage("medium voltage")
        or _find_by_voltage("low voltage")
    )

