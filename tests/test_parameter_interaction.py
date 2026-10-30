"""Parameters combined: no-op scenarios, location rows and stacking."""

import pytest

from conftest import changed_amounts, exchange_amounts
from expected_changes import (
    BACKFILLING,
    BIOLEACHING,
    CO2,
    COMBINED,
    COMPRESSED_AIR,
    CONC,
    CU,
    CU_MINE,
    DIESEL,
    DIESEL_CO2,
    DIESEL_MJ_PER_KG,
    ELEC_HV,
    ELEC_HV_GROUP,
    ELEC_MV,
    EXPECTED_CHANGES,
    HPSR,
    HYDROGEN,
    LIME,
    KWH,
    MINE_ID,
    MINE_NC,
    NG_HP,
    HFO,
    HP_HEAT,
    HP_STEAM,
    NI_CONC,
    NI_MINING,
    NI_SMELT,
    NI_STEAM,
    ONSITE_ELEC,
    ORE,
    ORE_MASS,
    RO_WATER,
    SLURRY_WATER,
    SMELT,
    STEAM,
    STEAM_DISTRICT,
    STEAM_KG,
    STEAM_KWH,
    STEAM_MJ,
    MJ_PER_KWH,
    NON_SULFIDIC,
    TAILINGS,
    TAP_WATER,
    WATER_KG_PER_M3,
    WATER_RESOURCE,
    diesel_kg_to_kwh,
    diesel_mj_to_kwh,
    DIESEL_BM,
)

LATERITE = ORE["nickel laterite"]  # all scenario: ore grade 2% -> 1% scales Ni mining first


def test_baseline_changes_nothing(run_scenario):
    before, after = run_scenario("baseline")
    assert changed_amounts(before, after) == {}


def test_value_below_default_changes_nothing(run_scenario, capsys):
    before, after = run_scenario("below_default")
    assert changed_amounts(before, after) == {}
    assert "below its default" in capsys.readouterr().out


def test_location_rows_apply_only_to_their_location(run_scenario):
    """mine electrification: ID row 0.5, NC row 0.2, no global row -> copper (CL) untouched."""
    before, after = run_scenario("location_rows")
    changed = changed_amounts(before, after)

    expected_id = {
        key: amount
        for key, amount in EXPECTED_CHANGES["mine electrification"].items()
        if key[:2] == (NI_MINING, "ID")
    }
    diesel_nc = MINE_NC[DIESEL] * 0.2
    expected_nc = {
        (NI_MINING, "NC", DIESEL): MINE_NC[DIESEL] - diesel_nc,
        (NI_MINING, "NC", ELEC_HV_GROUP): diesel_kg_to_kwh(diesel_nc),
        (NI_MINING, "NC", CO2): MINE_NC[CO2] - diesel_nc * DIESEL_MJ_PER_KG * DIESEL_CO2,
    }
    assert set(changed) == set(expected_id) | set(expected_nc)
    for key, amount in {**expected_id, **expected_nc}.items():
        assert changed[key] == pytest.approx(amount), key
    assert not any(key[0] == CU_MINE for key in changed)


# --- "all" scenario: every parameter with value 0.5, applied in parameter_mapping.yml order ---


def test_added_electricity_is_reduced_by_later_parameters(run_scenario):
    """Stacking in YAML order: electricity added by mine electrification is then halved by energy
    efficiency, halved by recovery efficiency and half of it is replaced by on-site renewables.
    A reordering of parameter_mapping.yml changes these numbers."""
    _, after = run_scenario("all")
    amounts = exchange_amounts(after)

    after_mine_electrification = (
        MINE_ID[ELEC_MV] * LATERITE
        + diesel_kg_to_kwh(MINE_ID[DIESEL] * LATERITE * 0.5)
        + diesel_mj_to_kwh(MINE_ID[DIESEL_BM] * LATERITE * 0.5)
    )
    remaining = after_mine_electrification * 0.5 * 0.5  # energy and recovery efficiency M/C
    assert amounts[(NI_MINING, "ID", ELEC_MV)] == pytest.approx(remaining * 0.5)
    assert amounts[(NI_MINING, "ID", ONSITE_ELEC)] == pytest.approx(remaining * 0.5)


def test_hydrogen_added_for_heat_is_reduced_by_material_efficiency(run_scenario):
    """Order-dependent stacking: material efficiency P/R ("hydrogen", 0.2 in 'all') runs after
    high T heat via H2 and also cuts the hydrogen it added. Moving high T heat after the
    efficiencies changes the result: the fuels would then be cut by energy efficiency (0.5)
    instead. Parameters with equal values that only scale flows commute, which is why 'all'
    gives material efficiency P/R a distinct value."""
    _, after = run_scenario("all")
    amounts = exchange_amounts(after)

    hydrogen_for_heat = (
        SMELT[NG_HP] * 0.5 * KWH["natural gas"]["cubic meter"]
        + SMELT[HFO] * 0.5 * KWH["heavy fuel oil"]["kilogram"]
    ) / KWH["hydrogen"]["kilogram"]
    # material efficiency P/R 0.2, then recovery efficiency P/R 0.5
    assert amounts[(NI_SMELT, "ID", HYDROGEN)] == pytest.approx(hydrogen_for_heat * 0.8 * 0.5)


def test_share_group_tailings_split_the_original_flow(run_scenario):
    """bioleaching 0.5 + backfilling 0.5 = all of the original tailings, half each."""
    _, after = run_scenario("all")
    amounts = exchange_amounts(after)

    scale = ORE_MASS * 0.5  # ore grade (1/G), then recovery efficiency M/C
    original = CONC[TAILINGS] * scale
    non_sulfidic = CONC[NON_SULFIDIC] * scale  # only backfilling applies to it
    assert amounts[(NI_CONC, "ID", TAILINGS)] == pytest.approx(0.0, abs=1e-12)
    assert amounts[(NI_CONC, "ID", BIOLEACHING)] == pytest.approx(original * 0.5)
    assert amounts[(NI_CONC, "ID", BACKFILLING)] == pytest.approx((original + non_sulfidic) * 0.5)
    assert amounts[(NI_CONC, "ID", NON_SULFIDIC)] == pytest.approx(non_sulfidic * 0.5)


def test_share_group_water_split_the_original_flow(run_scenario):
    """water circularity 0.5 + water source 0.5 = all of tap water and water withdrawal."""
    _, after = run_scenario("all")
    amounts = exchange_amounts(after)

    # after ore grade and recovery efficiency M/C
    tap_water = MINE_ID[TAP_WATER] * LATERITE * 0.5  # kg
    withdrawal = MINE_ID[WATER_RESOURCE] * LATERITE * 0.5  # m3
    assert amounts[(NI_MINING, "ID", TAP_WATER)] == pytest.approx(0.0, abs=1e-12)
    assert amounts[(NI_MINING, "ID", WATER_RESOURCE)] == pytest.approx(0.0, abs=1e-12)
    assert amounts[(NI_MINING, "ID", SLURRY_WATER)] == pytest.approx(
        0.5 * (tap_water / WATER_KG_PER_M3 + withdrawal)
    )
    assert amounts[(NI_MINING, "ID", RO_WATER)] == pytest.approx(
        0.5 * (tap_water + withdrawal * WATER_KG_PER_M3)
    )


def test_additional_inventories_are_parametrized_too(run_scenario):
    """The HPSR inventory is a purification/refining activity, so P/R efficiencies apply."""
    before, after = run_scenario("all")
    key = (HPSR, "GLO", "market group for electricity, high voltage")
    # energy efficiency P/R and recovery efficiency P/R, both 0.5
    assert exchange_amounts(after)[key] == pytest.approx(exchange_amounts(before)[key] * 0.5 * 0.5)


def test_copper_electricity_in_all_scenario(run_scenario):
    """Copper matches mining and concentration; each parameter still applies once."""
    _, after = run_scenario("all")
    amounts = exchange_amounts(after)

    copper = ORE["copper"]
    after_mine_electrification = CU[ELEC_HV] * copper + diesel_kg_to_kwh(CU[DIESEL] * copper * 0.5)
    remaining = after_mine_electrification * 0.5 * 0.5  # energy and recovery efficiency M/C
    assert amounts[(CU_MINE, "CL", ELEC_HV)] == pytest.approx(remaining * 0.5)


def test_runs_are_independent(run_scenario):
    """Caches and module state must not leak between scenarios: same input, same output."""
    _, first = run_scenario("all")
    run_scenario("only_biobased reductant")
    run_scenario("only_water circularity")
    _, second = run_scenario("all")
    assert exchange_amounts(first) == pytest.approx(exchange_amounts(second))


def test_heat_pump_steam_stacks_with_efficiency_parameters(run_scenario):
    """Later parameters also act on the exchanges added by steam via heat pump (YAML order).

    Steam via heat pump (0.5) comes first; then energy efficiency P/R (0.5) cuts conventional
    and heat pump steam alike and recovery efficiency P/R (0.5) cuts everything. Material
    efficiency P/R (0.2) only touches conventional steam ("chemical"). High T heat via H2 leaves
    all steam alone, also the district heat from steam.
    """
    _, after = run_scenario("all")
    amounts = exchange_amounts(after)
    energy, material, recovery = 0.5, 0.2, 0.5

    assert amounts[(NI_STEAM, "ID", STEAM_KG)] == pytest.approx(
        STEAM[STEAM_KG] * 0.5 * energy * (1 - material) * recovery
    )
    assert amounts[(NI_STEAM, "ID", HP_STEAM)] == pytest.approx(
        STEAM[STEAM_KG] * 0.5 * energy * recovery
    )
    assert amounts[(NI_STEAM, "ID", STEAM_DISTRICT)] == pytest.approx(
        STEAM[STEAM_DISTRICT] * 0.5 * energy * recovery
    )
    heat_pump_heat = STEAM[STEAM_MJ] + STEAM[STEAM_DISTRICT] + STEAM[STEAM_KWH] * MJ_PER_KWH
    assert amounts[(NI_STEAM, "ID", HP_HEAT)] == pytest.approx(
        heat_pump_heat * 0.5 * energy * recovery
    )


def test_combined_stage_activity_gets_only_the_later_stage_efficiency(run_scenario):
    """Activities matching mining/concentration AND purification/refining only get the P/R
    efficiency parameters, even if the M/C parameters are active too ('all')."""
    before, after = run_scenario("all")
    original, amounts = exchange_amounts(before), exchange_amounts(after)
    energy, material, recovery = 0.5, 0.2, 0.5

    for activity in COMBINED:
        key = (activity, "ID")
        # energy efficiency P/R, then recovery efficiency P/R (M/C would halve twice more)
        assert amounts[(*key, COMPRESSED_AIR)] == pytest.approx(
            original[(*key, COMPRESSED_AIR)] * (1 - energy) * (1 - recovery)
        )
        assert amounts[(*key, LIME)] == pytest.approx(
            original[(*key, LIME)] * (1 - material) * (1 - recovery)
        )
