"""Utility functions for modifying wurst-format LCI databases."""

from typing import Dict, List
import bw2data as bd
import wurst as ws

from lci_model.extract import extract_additional_lcis

# Cache to avoid repeatedly scanning the background database for the same lookup
_PROVIDER_CACHE = {}
# Cache background database content as a list to prevent re-instantiation and full iteration
_BG_DATASETS_CACHE = {}


def _get_bg_datasets(bg_db: str):
    """Return cached list of background datasets to avoid repeated Database iteration."""
    if bg_db not in _BG_DATASETS_CACHE:
        _BG_DATASETS_CACHE[bg_db] = list(bd.Database(bg_db))
    return _BG_DATASETS_CACHE[bg_db]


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
    # Find producer activity by name, reference product, and location
    producer = ws.get_one(
        database,
        ws.equals("name", producer_activity_name),
        ws.equals("reference product", producer_reference_product),
        ws.equals("location", producer_location)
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
    bg_db: str,
    activity: Dict,
    exchange: Dict,
    *,
    parameter_name: str,
    product_names: str | List[str] | None = None,
    producer_names: str | List[str] | None = None,
    amount: float = 0,
    provider_cache: Dict | None = None,
) -> None:
    """
    Add a technosphere exchange pointing to a market for the given product(s)
    or producer(s) in the background DB.


    Args:
        bg_db (str): The name of the background database.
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
    # Deduplicate while preserving order to keep cache keys stable
    seen = set()
    location_priority = [loc for loc in location_priority if not (loc in seen or seen.add(loc))]

    cache_key = (
        bg_db,
        tuple(product_names) if product_names else None,
        tuple(producer_names) if producer_names else None,
        tuple(location_priority),
    )

    provider = cache.get(cache_key)

    # Try product names first
    if product_names:
        for product_name in product_names:
            # First pass: try to find market datasets at any of the priority locations
            for loc in location_priority:
                if provider:
                    break
                for ds in datasets:
                    if (
                        ds.get("reference product") == product_name
                        and ds.get("location") == loc
                    ):
                        if "market" in ds.get("name", "").lower():
                            provider = ds
                            break
            
            # Second pass: if no market found, accept any provider at priority locations
            if not provider:
                for loc in location_priority:
                    if provider:
                        break
                    for ds in datasets:
                        if (
                            ds.get("reference product") == product_name
                            and ds.get("location") == loc
                        ):
                            provider = ds
                            break

            if provider:
                break
    
    # Try producer names if no product found
    if not provider and producer_names:
        for producer_name in producer_names:
            # First pass: try to find market datasets at any of the priority locations
            for loc in location_priority:
                if provider:
                    break
                for ds in datasets:
                    if producer_name in ds.get("name", "") and ds.get("location") == loc:
                        if "market" in ds.get("name", "").lower():
                            provider = ds
                            break
            
            # Second pass: if no market found, accept any provider at priority locations
            if not provider:
                for loc in location_priority:
                    if provider:
                        break
                    for ds in datasets:
                        if producer_name in ds.get("name", "") and ds.get("location") == loc:
                            provider = ds
                            break
            
            if provider:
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

    cache.setdefault(cache_key, provider)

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

