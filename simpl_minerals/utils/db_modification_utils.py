"""Helpers for modifying wurst-format LCI activities and adding exchanges to them.

Inputs are wurst activities and exchanges from the parameter handlers plus the background
database (Brightway name or wurst list). Outputs are in-place changes to those activities.
"""

import copy
import hashlib
import re
from typing import Any, Callable

import bw2data as bd

# Activities and exchanges are plain wurst dictionaries.
Record = dict[str, Any]

# Caches keyed on id() of an in-memory list store (source, value) entries and are read
# through _cache_get, which verifies the source is still the same object. CPython reuses
# ids of garbage-collected lists (e.g. per-scenario database copies), so an id alone
# could hand back dicts belonging to a dead database.

# Cache to avoid repeatedly scanning the background database for the same lookup
_PROVIDER_CACHE: dict = {}
# Cache background database content as a list to prevent re-instantiation and full iteration
_BG_DATASETS_CACHE: dict = {}
# Cache prebuilt provider indexes per background DB key for fast lookups
_BG_PROVIDER_INDEX_CACHE: dict = {}
# Cache producer lookups for additional inventories to avoid repeated ws.get_one scans
_ADDITIONAL_PRODUCER_INDEX_CACHE: dict = {}
# Cache whether a background source can resolve specific producer lookups
_BG_CAPABILITY_CACHE: dict = {}
# Cache supplier indexes per wurst activities-list identity and size
_SUPPLIER_INDEX_CACHE: dict = {}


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
        _SUPPLIER_INDEX_CACHE,
    ):
        cache.clear()


def _bg_cache_key(bg_db: str | list[Record]) -> Any:
    """Return a stable cache key for a background database name or in-memory list."""
    return id(bg_db) if isinstance(bg_db, list) else bg_db


def _cache_get(cache: dict, key: Any, source: Any) -> Any:
    """Return the cached value for key if it was stored for this source, else None.

    Lists are compared by identity (their id may be reused after garbage collection);
    other sources such as Brightway database names are compared by equality.

    Args:
        cache: Cache dictionary of key -> (source, value).
        key: Cache key.
        source: The object the value was derived from.

    Returns:
        The cached value, or None on a miss or a stale entry.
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


def _bg_can_supply_producer_name(bg_db: str | list[Record], producer_name: str) -> bool:
    """Return whether bg_db appears to contain a producer matching producer_name.

    Args:
        bg_db: Background database name or wurst list.
        producer_name: Producer name to look for (case-insensitive substring).

    Returns:
        True for Brightway names (the lookup is tried directly) or when a wurst dataset
        name contains producer_name.
    """
    key = (_bg_cache_key(bg_db), f"producer::{producer_name}")
    cached = _cache_get(_BG_CAPABILITY_CACHE, key, bg_db)
    if cached is not None:
        return cached

    if isinstance(bg_db, str):
        can_supply = True
    else:
        needle = producer_name.lower()
        can_supply = any(needle in str(ds.get("name", "")).lower() for ds in bg_db)
    _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, can_supply)
    return can_supply


def _set_bg_producer_capability(
    bg_db: str | list[Record], producer_name: str, value: bool
) -> None:
    """Update cached producer capability for a background source."""
    key = (_bg_cache_key(bg_db), f"producer::{producer_name}")
    _cache_set(_BG_CAPABILITY_CACHE, key, bg_db, value)


def _get_additional_producer_index(database: list[Record]) -> dict[tuple[str, str, str], Record]:
    """Build or return the cached (name, product, location) index of a wurst database."""
    cache_key = (id(database), len(database))
    cached = _cache_get(_ADDITIONAL_PRODUCER_INDEX_CACHE, cache_key, database)
    if cached is not None:
        return cached

    index: dict[tuple[str, str, str], Record] = {}
    for ds in database:
        name = ds.get("name")
        product = ds.get("reference product")
        location = ds.get("location")
        if not (isinstance(name, str) and isinstance(product, str) and isinstance(location, str)):
            continue
        index.setdefault((name, product, location), ds)

    _cache_set(_ADDITIONAL_PRODUCER_INDEX_CACHE, cache_key, database, index)
    return index


def _get_bg_datasets(bg_db: str | list[Record]) -> list[Record]:
    """Return the datasets of a background database, caching Brightway reads.

    Args:
        bg_db: Brightway database name, or an already-extracted wurst list that is
            returned as-is.

    Returns:
        List of background datasets.
    """
    if isinstance(bg_db, list):
        return bg_db
    if bg_db not in _BG_DATASETS_CACHE:
        _BG_DATASETS_CACHE[bg_db] = list(bd.Database(bg_db))
    return _BG_DATASETS_CACHE[bg_db]


def _get_provider_indexes(bg_db_key: Any, datasets: list[Record]) -> tuple[dict, dict]:
    """Return cached provider indexes for product/location and location queries.

    Args:
        bg_db_key: Cache key of the background database.
        datasets: Background datasets to index.

    Returns:
        Index (reference product, location) -> (market provider, any provider), and index
        location -> datasets.
    """
    cached = _cache_get(_BG_PROVIDER_INDEX_CACHE, bg_db_key, datasets)
    if cached is not None:
        return cached

    by_product_location: dict[tuple[str, str], tuple[Record | None, Record | None]] = {}
    by_location: dict[str, list[Record]] = {}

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


def scale_exchange_amount(exchange: Record, factor: float) -> tuple[float, float]:
    """Scale an exchange amount by a factor.

    Args:
        exchange: Exchange dictionary, modified in place.
        factor: Multiplier applied to the amount.

    Returns:
        The original and the new amount.
    """
    original_amount = exchange.get("amount", 0)
    new_amount = original_amount * factor
    exchange["amount"] = new_amount
    return original_amount, new_amount


def add_parameter_comment(exchange: Record, amount: float, parameter_name: str) -> None:
    """Attach a standardized parameter-change comment to a newly created exchange.

    Args:
        exchange: Exchange dictionary, modified in place.
        amount: Amount that was added.
        parameter_name: Name of the parameter responsible for the change.
    """
    sign = "+" if amount >= 0 else "-"
    unit = exchange.get("unit")
    exchange["comment"] = (
        f'Applying the parameter "{parameter_name}" added this flow with {sign}{amount:.6g} {unit}.'
    )


def was_modified_by(exchange: Record, parameter_name: str) -> bool:
    """Check whether an exchange comment already records a change by a parameter.

    Args:
        exchange: Exchange dictionary to check.
        parameter_name: Name of the parameter.

    Returns:
        True when the exchange comment mentions the parameter.
    """
    return f'Applying the parameter "{parameter_name}"' in str(exchange.get("comment") or "")


def append_parameter_change_comment(
    exchange: Record,
    parameter_name: str,
    original_amount: Any,
    value_note: str = "",
) -> None:
    """Append a human-readable change note to an exchange comment field.

    Args:
        exchange: Exchange dictionary to annotate.
        parameter_name: Name of the applied parameter.
        original_amount: Exchange amount before modification.
        value_note: Optional note on how the applied value was derived.
    """
    original = float(original_amount)
    updated = float(exchange.get("amount", original_amount))
    unit = exchange.get("unit", "")
    comment_line = (
        f'Applying the parameter "{parameter_name}" changed this flow '
        f"by {updated - original:.6g} {unit}."
        f"{value_note}"
    )

    existing_comment = str(exchange.get("comment") or "")
    if existing_comment and not existing_comment.endswith("\n"):
        existing_comment += "\n"

    exchange["comment"] = f"{existing_comment}{comment_line}\n"


def scale_and_comment_exchange(exchange: Record, factor: float, parameter_name: str) -> None:
    """Scale an exchange amount by a factor and record the change in its comment.

    Args:
        exchange: Exchange dictionary, modified in place.
        factor: Multiplier applied to the exchange amount.
        parameter_name: Name of the parameter responsible for the change.
    """
    original_amount, _ = scale_exchange_amount(exchange, factor)
    append_parameter_change_comment(exchange, parameter_name, original_amount)


def get_production_amount(activity: Record, default: float = 1.0) -> float:
    """Return the amount of the activity's production exchange.

    Args:
        activity: Activity dict containing exchanges.
        default: Amount returned when no production exchange exists.

    Returns:
        Production exchange amount, or default when none is found.
    """
    for exch in activity.get("exchanges", []):
        if exch.get("type") == "production":
            return exch.get("amount", default)
    return default


def find_exchange_by_name(
    activity: Record, name_part: str, exchange_type: str = "technosphere"
) -> Record | None:
    """Find the first exchange of a type whose name contains a substring (case-insensitive).

    Args:
        activity: Activity dict containing exchanges.
        name_part: Substring to look for in the exchange name.
        exchange_type: Exchange type to consider.

    Returns:
        The first matching exchange, or None if not found.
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


def _get_supplier_indexes(
    activities: list[Record],
) -> tuple[dict[tuple, Record], dict[tuple, list[Record]]]:
    """Build or return cached (database, code) and (name, location) activity indexes."""
    cache_key = (id(activities), len(activities))
    cached = _cache_get(_SUPPLIER_INDEX_CACHE, cache_key, activities)
    if cached is not None:
        return cached

    by_key: dict[tuple, Record] = {}
    by_name_location: dict[tuple, list[Record]] = {}
    for act in activities:
        by_key.setdefault((act.get("database"), act.get("code")), act)
        by_name_location.setdefault((act.get("name"), act.get("location")), []).append(act)

    _cache_set(_SUPPLIER_INDEX_CACHE, cache_key, activities, (by_key, by_name_location))
    return by_key, by_name_location


def find_supplying_activity(activities: list[Record], exchange: Record) -> Record | None:
    """Find the activity in a wurst database that supplies a technosphere exchange.

    The exchange's "input" (database, code) key is used first; if it does not resolve,
    the activity is matched by name, reference product and location.

    Args:
        activities: The complete wurst database.
        exchange: Technosphere exchange whose supplier is searched.

    Returns:
        The supplying activity, or None if not found.
    """
    by_key, by_name_location = _get_supplier_indexes(activities)

    input_key = exchange.get("input")
    if input_key and tuple(input_key) in by_key:
        return by_key[tuple(input_key)]

    product = exchange.get("product") or exchange.get("reference product")
    for act in by_name_location.get((exchange.get("name"), exchange.get("location")), []):
        if product is None or act.get("reference product") == product:
            return act
    return None


def _bw_activity_to_wurst(activity: Any) -> Record:
    """Convert a Brightway activity to a wurst-format dictionary.

    Args:
        activity: Brightway activity node.

    Returns:
        Wurst activity with its exchanges, each carrying the name, product, location and unit
        of its input.
    """
    exchanges = []
    for exc in activity.exchanges():
        source = exc.input
        exchange = {
            "name": source.get("name"),
            "unit": source.get("unit"),
            "amount": exc.amount,
            "type": exc.get("type"),
            "input": source.key,
            "database": source.get("database"),
        }
        if exchange["type"] == "biosphere":
            exchange["categories"] = source.get("categories")
        else:
            exchange["product"] = source.get("reference product")
            exchange["location"] = source.get("location")
        exchanges.append(exchange)

    return {
        "name": activity.get("name"),
        "reference product": activity.get("reference product"),
        "location": activity.get("location"),
        "unit": activity.get("unit"),
        "database": activity.get("database"),
        "code": activity.get("code"),
        "comment": activity.get("comment", ""),
        "exchanges": exchanges,
    }


def find_supplier_dataset(
    activities: list[Record], bg_db: str | list[Record], exchange: Record
) -> Record | None:
    """Find the dataset that supplies a technosphere exchange, in the foreground or background.

    Args:
        activities: Complete wurst database, searched first.
        bg_db: Background database name or wurst list.
        exchange: Technosphere exchange whose supplier is searched.

    Returns:
        The supplier in wurst format, or None if it cannot be found.
    """
    supplier = find_supplying_activity(activities, exchange)
    if supplier is not None:
        return supplier

    input_key = exchange.get("input")
    if isinstance(bg_db, str) and input_key and tuple(input_key)[0] == bg_db:
        try:
            return _bw_activity_to_wurst(bd.get_activity(tuple(input_key)))
        except Exception:  # key not in the Brightway database
            pass

    wanted = (exchange.get("name"), exchange.get("location"))
    for dataset in _get_bg_datasets(bg_db):
        if (dataset.get("name"), dataset.get("location")) == wanted:
            return dataset if isinstance(dataset, dict) else _bw_activity_to_wurst(dataset)
    return None


def find_activity(
    activities: list[Record], name: str, reference_product: str, location: str
) -> Record | None:
    """Return the activity with this name, reference product and location, or None."""
    return _get_additional_producer_index(activities).get((name, reference_product, location))


def copy_activity(source: Record, name: str, reference_product: str, database: str) -> Record:
    """Deep-copy an activity under a new name, reference product and code.

    Args:
        source: Activity to copy.
        name: Name of the copy.
        reference_product: Reference product of the copy.
        database: Database of the copy.

    Returns:
        The copy, with a deterministic code and a production exchange without input link.
    """
    new_activity = copy.deepcopy(source)
    new_activity.update(
        {
            "name": name,
            "reference product": reference_product,
            "database": database,
            "code": hashlib.md5(
                f"{database}|{name}|{source.get('location')}".encode()
            ).hexdigest(),
        }
    )
    for exchange in new_activity.get("exchanges", []):
        if exchange.get("type") == "production":
            exchange.pop("input", None)
            exchange.pop("output", None)
    return new_activity


def get_or_create_substituted_copy(
    supplier: Record,
    database: str,
    activities: list[Record],
    *,
    name_terms: tuple[str, ...],
    new_term: str,
    names_included: tuple[str, ...],
    names_excluded: tuple[str, ...],
    units: tuple[str, ...],
    substitute: Callable[[Record, Record], None],
) -> Record | None:
    """Return a copy of a dataset in which the specified technosphere inputs are substituted.

    The copy is created once, appended to activities and reused afterwards. In its name and
    reference product, the name_terms are replaced by new_term (if none occurs in the name,
    new_term is appended to it). Every technosphere input of the copy whose name contains one
    of names_included, none of names_excluded and whose unit is in units is passed to
    substitute together with the copy.

    Args:
        supplier: Dataset to copy.
        database: Database of the copy.
        activities: Complete wurst database, extended with the copy.
        name_terms: Terms replaced by new_term in the name (longest first).
        new_term: Term that replaces name_terms.
        names_included: Input names (substrings) to substitute.
        names_excluded: Input names (substrings) that are not substituted.
        units: Units of the inputs to substitute.
        substitute: Called as substitute(copy, exchange) for each input to substitute; it
            modifies the copy in place.

    Returns:
        The substituted copy, or None if the supplier has no input to substitute.
    """
    pattern = "|".join(re.escape(term) for term in name_terms)

    def rename(text: str) -> str:
        return re.sub(pattern, new_term, text, flags=re.IGNORECASE)

    name = rename(supplier["name"])
    if name == supplier["name"]:
        name = f"{name}, {new_term}"
    product = rename(supplier["reference product"])

    existing = find_activity(activities, name, product, supplier["location"])
    if existing is not None:
        return existing

    substituted_copy = copy_activity(supplier, name, product, database)
    to_substitute = [
        exch
        for exch in substituted_copy["exchanges"]
        if exch.get("type") == "technosphere"
        and exch.get("unit") in units
        and any(term in exch.get("name", "").lower() for term in names_included)
        and not any(term in exch.get("name", "").lower() for term in names_excluded)
    ]
    if not to_substitute:
        return None

    for exch in to_substitute:
        substitute(substituted_copy, exch)
    activities.append(substituted_copy)
    return substituted_copy


def add_exchange_to_activity(
    database: list[Record],
    activity: Record,
    producer_activity_name: str,
    producer_reference_product: str,
    producer_location: str,
    amount: float,
    parameter_name: str,
) -> None:
    """Add an exchange to an activity, linked to a producer from the additional inventories.

    The producer is found by name, reference product, and location.

    Args:
        database: The database to search for the producer activity.
        activity: The activity to which the exchange should be added, modified in place.
        producer_activity_name: The name of the producer activity to link.
        producer_reference_product: The reference product of the producer activity.
        producer_location: The location of the producer activity.
        amount: The amount of the exchange.
        parameter_name: Name of the parameter responsible for creating this exchange.

    Raises:
        ValueError: If the producer activity is not found in the database.
    """
    producer_index = _get_additional_producer_index(database)
    producer = producer_index.get(
        (producer_activity_name, producer_reference_product, producer_location)
    )

    if producer is None:
        raise ValueError(
            f"Producer activity not found in database: "
            f"name='{producer_activity_name}', "
            f"reference product='{producer_reference_product}', "
            f"location='{producer_location}'"
        )

    exchange = {
        "name": producer.get("name"),
        "product": producer.get("reference product"),
        "amount": amount,
        "unit": producer.get("unit"),
        "location": producer.get("location"),
        "type": "technosphere",
        "database": producer.get("database"),
    }
    add_parameter_comment(exchange, amount, parameter_name)
    activity.setdefault("exchanges", []).append(exchange)


def _as_name_list(names: str | list[str] | None) -> list[str]:
    """Normalize a single name, a list of names or None to a list."""
    if names is None:
        return []
    return [names] if isinstance(names, str) else list(names)


def _location_priority(
    activity: Record, exchange: Record, default_location: str | list[str] | None
) -> list[str]:
    """Return provider locations in search order, without duplicates.

    Order: activity location, exchange location, World/GLO/RoW, then default_location.
    """
    locations = [activity.get("location"), exchange.get("location"), "World", "GLO", "RoW"]
    locations.extend(_as_name_list(default_location))
    # dict.fromkeys deduplicates while preserving order, keeping cache keys stable
    return list(dict.fromkeys(loc for loc in locations if loc))


def _find_provider_by_product(
    by_product_location: dict, product_names: list[str], locations: list[str]
) -> Record | None:
    """Find a provider by reference product, preferring markets at priority locations."""
    for product_name in product_names:
        for pick in (0, 1):  # 0: market provider, 1: any provider
            for loc in locations:
                provider = by_product_location.get((product_name, loc), (None, None))[pick]
                if provider is not None:
                    return provider
    return None


def _find_provider_by_producer(
    by_location: dict, producer_names: list[str], locations: list[str]
) -> Record | None:
    """Find a provider whose name contains a producer name, preferring markets."""
    for producer_name in producer_names:
        needle = producer_name.lower()
        for require_market in (True, False):
            for loc in locations:
                for ds in by_location.get(loc, []):
                    dataset_name = ds.get("name", "").lower()
                    if needle in dataset_name and (not require_market or "market" in dataset_name):
                        return ds
    return None


def add_exchange_from_background(
    bg_db: str | list[Record],
    activity: Record,
    exchange: Record,
    *,
    parameter_name: str,
    product_names: str | list[str] | None = None,
    producer_names: str | list[str] | None = None,
    amount: float = 0,
    default_location: str | list[str] | None = None,
) -> Record:
    """Add a technosphere exchange pointing to a provider for the given product(s) or producer(s).

    Args:
        bg_db: Background database name or a wurst list.
        activity: The activity to add the exchange to, modified in place.
        exchange: The exchange to which the new exchange is related.
        parameter_name: Name of the parameter responsible for creating this exchange.
        product_names: The name(s) of the product(s) for the new exchange.
        producer_names: The name(s) of the producer(s) for the new exchange.
        amount: The amount for the new exchange.
        default_location: Extra location(s) tried last when searching a provider.

    Returns:
        The newly created exchange dictionary (also appended to the activity).

    Raises:
        ValueError: If no provider is found or if neither product_names nor producer_names
            is provided.
    """
    if not product_names and not producer_names:
        raise ValueError("Either product_names or producer_names must be provided")

    products = _as_name_list(product_names)
    producers = _as_name_list(producer_names)
    locations = _location_priority(activity, exchange, default_location)

    cache_key = (_bg_cache_key(bg_db), tuple(products), tuple(producers), tuple(locations))
    provider = _cache_get(_PROVIDER_CACHE, cache_key, bg_db)

    if provider is None:
        by_product_location, by_location = _get_provider_indexes(
            _bg_cache_key(bg_db), _get_bg_datasets(bg_db)
        )
        provider = _find_provider_by_product(by_product_location, products, locations)
        if provider is None:
            provider = _find_provider_by_producer(by_location, producers, locations)

    if provider is None:
        search_info = []
        if products:
            search_info.append(f"products: {products}")
        if producers:
            search_info.append(f"producers: {producers}")
        raise ValueError(
            f"No provider found in background DB '{bg_db}' for any of the {', '.join(search_info)}"
        )

    _cache_set(_PROVIDER_CACHE, cache_key, bg_db, provider)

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
    add_parameter_comment(new_exchange, amount, parameter_name)
    activity.setdefault("exchanges", []).append(new_exchange)

    return new_exchange


def add_exchange_from_background_or_additional(
    *,
    bg_db: str | list[Record],
    activity: Record,
    exchange: Record,
    activities: list[Record],
    amount: float,
    parameter_name: str,
    product_name: str,
    producer_name: str,
    location: str,
) -> None:
    """Add a producer exchange from the background, falling back to additional inventories.

    If a technosphere exchange whose name contains producer_name already exists in the
    activity, the amount is added to that exchange and its comment is updated instead of
    creating a duplicate.

    Args:
        bg_db: Background database name or a wurst list.
        activity: The activity to add the exchange to, modified in place.
        exchange: The exchange to which the new exchange is related.
        activities: Full wurst database, searched for the additional inventories.
        amount: The amount for the new exchange.
        parameter_name: Name of the parameter responsible for the change.
        product_name: Reference product of the additional-inventory producer.
        producer_name: Name of the producer to link.
        location: Location of the additional-inventory producer, also a fallback location
            for the background search.

    Raises:
        ValueError: If the producer is found neither in the background nor in activities.
    """
    needle = producer_name.lower()
    existing = next(
        (
            exch
            for exch in activity.get("exchanges", [])
            if exch.get("type") == "technosphere" and needle in exch.get("name", "").lower()
        ),
        None,
    )
    if existing is not None:
        existing["amount"] = existing.get("amount", 0) + amount
        add_parameter_comment(existing, amount, parameter_name)
        return

    if _bg_can_supply_producer_name(bg_db, producer_name):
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


def add_to_electricity_exchange(
    activity: Record,
    exchange: Record,
    bg_db: str | list[Record],
    amount: float,
    parameter_name: str,
) -> None:
    """Add electricity demand to an activity, creating a high voltage exchange if needed.

    Args:
        activity: Activity to modify.
        exchange: The exchange being replaced by electricity, used for location lookup.
        bg_db: Background database name or a wurst list.
        amount: Electricity amount to add.
        parameter_name: Name of the parameter responsible for the change.
    """
    electricity_exchange = find_electricity_exchange(activity)
    if electricity_exchange:
        electricity_exchange["amount"] = electricity_exchange.get("amount", 0) + amount
    else:
        add_exchange_from_background(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            product_names="electricity, high voltage",
            amount=amount,
            parameter_name=parameter_name,
        )


def find_electricity_exchange(activity: Record) -> Record | None:
    """Find an existing electricity exchange in an activity by voltage priority.

    Priority order: high voltage > medium voltage > low voltage.

    Args:
        activity: Activity dict containing exchanges.

    Returns:
        The matching exchange or None if not found.
    """
    exchanges = activity.get("exchanges", [])

    def _find_by_voltage(voltage: str) -> Record | None:
        for exch in exchanges:
            if exch.get("type") == "technosphere" and voltage in exch.get("name", "").lower():
                return exch
        return None

    return (
        _find_by_voltage("high voltage")
        or _find_by_voltage("medium voltage")
        or _find_by_voltage("low voltage")
    )
