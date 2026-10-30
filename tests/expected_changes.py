"""The specification of the test suite: what every parameter must change in fg_test.

For each parameter, the scenario "only_<parameter>" of tests/data/test_parameters.xlsx applies
that parameter alone with value D = 0.5 (ore grade: 2% -> 1%). EXPECTED_CHANGES lists every
exchange whose amount must change (or be added), with its new amount. Every exchange that is not
listed must keep its amount. Keys are (activity name, activity location, exchange name);
amounts of exchanges with the same key are summed (matrix view).

Single sources of truth: original amounts are read from tests/data/fg_test.xlsx, constants from
config/model_variables.yml (model_var) and the conversion/emission factor tables of the package.
The formulas below are the model rules (see docs/source/parameters.rst) written out by hand.
"""

from conftest import FG_FILE, workbook_amounts
from simpl_minerals.transform.handlers import model_var
from simpl_minerals.utils.direct_emissions_utils import FUEL_EMISSION_FACTORS
from simpl_minerals.utils.energy_conversion_utils import ENERGY_DENSITIES_KWH
from simpl_minerals.utils.other_unit_conversion_utils import WATER_DENSITY

D = 0.5  # applied parameter value of every only_<parameter> scenario (also in the workbook)

# Activities of tests/data/fg_test.xlsx
NI_MINING = "[M] Nickel (Ni) ore mining (for FeNi)"  # ID, and an "NC" twin
NI_CONC = "[C] Ni ore concentration (for NiSO4)"
CU_MINE = "Copper (Cu) ore mining and concentration"
NI_SMELT = "Nickel (Ni) smelting"
RKEF = "[P+R] Ferronickel (FeNi) production - Rotary-Kiln Electric Furnace (RKEF)"
NIO_RKEF = "[P+R] Nickel oxide (NiO) production - RKEF"
FENI_ROUTE = "Laterite ore mining and FeNi production through RKEF"
NIO_ROUTE = "Laterite ore mining and NiO production through RKEF"
NI_STEAM = "Nickel (Ni) purification, steam use"
AL_INGOT = "Al ingot production"
ANODE = "[P] Anode/Paste production"
ELECTROLYSIS = "[R] Electrolysis"
HALL_HEROULT = "Hall-Heroult electrolysis for primary aluminium"
# Match mining/concentration AND purification/refining: only the P/R efficiency parameters apply
COMBINED = ["[M+C+P+R] Combined stage test", "[M+C+P] Combined stage test, no refining"]
ORE_GRADE_TARGETS = {  # one exchange (explosive) per material-specific mining activity, GLO
    "nickel sulfide": "[M] Nickel (Ni) sulfide ore mining",
    "lithium spodumene": "[M] Spodumene mining",
    "lead": "[M] Lead (Pb) ore mining",
    "zinc": "[M] Zinc (Zn) ore mining",
    "gold": "[M] Gold (Au) ore mining",
    "manganese": "[M] Manganese (Mn) ore mining",
    "other": "[M] Aluminium (Al) bauxite mining",  # no specific parameter: all flows scale with 1/G
}

# Exchanges
DIESEL = "market for diesel"
DIESEL_BM = "market for diesel, burned in building machine"
ELEC_MV = "market for electricity, medium voltage"
ELEC_HV = "market for electricity, high voltage"
ELEC_HV_GROUP = "market group for electricity, high voltage"
TAP_WATER = "market group for tap water"
TOVEX = "market for explosive, tovex"
TAILINGS = "treatment of sulfidic tailings, generic, tailings impoundment"
NON_SULFIDIC = "treatment of non-sulfidic tailings, generic, tailings impoundment"
OVERBURDEN = "market for non-sulfidic overburden, off-site"
WASTEWATER = "market for wastewater, average"
LAND = "Transformation, from unspecified"
CU_RESOURCE = "Copper"
GANGUE = "Gangue"
SILVER = "Silver"  # by-product of the Cu and Au mine, excluded in the mapping
AU_RESOURCE = "Gold"
PB_RESOURCE = "Lead"
ZN_RESOURCE = "Zinc"
LFO_HEAT = "heat production, light fuel oil, at industrial furnace 1MW"
LPG = "market for liquefied petroleum gas"
LIME = "market for lime"
COMPRESSED_AIR = "market for compressed air, 800 kPa gauge"
CHEMICAL = "market for chemical, organic"
SULFURIC = "market for sulfuric acid"
STEAM_KG = "steam production, as energy carrier, in chemical industry"
STEAM_MJ = "market for heat, from steam, industrial"
STEAM_KWH = "market for steam, electrically generated"
STEAM_DISTRICT = "market for heat, district or industrial, from steam"  # decoy of H2 heat
STEAM_TURBINE = "market for steam turbine"  # unit "unit": matched by name, not substituted
COKE = "market for coke"
HARD_COAL = "market for hard coal"
COAL_GAS = "market for coal gas"
COAL_HEAT = "heat production, at hard coal industrial furnace 1-10MW"
NG_HP = "market for natural gas, high pressure"
NG_HEAT = "market for heat, district or industrial, natural gas"
HFO = "market for heavy fuel oil"
HYDROGEN = "market for hydrogen, gaseous, low pressure"
CO2 = "Carbon dioxide, fossil"
CO = "Carbon monoxide, fossil"
CH4 = "Methane, fossil"
N2O = "Dinitrogen monoxide"
WATER_EMISSION = "Water"
WATER_RESOURCE = "Water, unspecified natural origin"

# Substitutes (additional inventories or background)
BATTERY_MACHINE = "usage, battery electric building machine"
BIOLEACHING = "treatment of sulfidic tailings, generic, bioleaching"
BACKFILLING = "treatment of sulfidic tailings, generic, backfilling"
HPSR = (
    "purification and refining of ferronickel (FeNi) - hydrogen-plasma smelting reduction (HPSR)"
)
ANODE_USAGE = "low consumable anode usage per 1kg of Al ingot"
H2_HEAT = "heat production, from hydrogen-fired one gigawatt gas turbine"
HP_STEAM = "steam production, via high temperature heat pump"
HP_HEAT = "heat from steam production, via high temperature heat pump"
BIOCARBON = "pelletized biocarbon production"
SLURRY_WATER = "flotation and mechanical dewatering of slurry"
RO_WATER = (
    "tap water production, seawater reverse osmosis, conventional pretreatment, baseline module, "
    "single stage"
)
ONSITE_ELEC = "electricity production, renewable energy system, on-site, with LFP battery storage"

# Original amounts of fg_test.xlsx: FG[(activity, location, exchange)]
FG = workbook_amounts(FG_FILE)


def fg(activity: str, location: str) -> dict[str, float]:
    """Original amounts of one fg_test activity: exchange name -> amount."""
    return {key[2]: amount for key, amount in FG.items() if key[:2] == (activity, location)}


MINE_ID, MINE_NC = fg(NI_MINING, "ID"), fg(NI_MINING, "NC")
CONC = fg(NI_CONC, "ID")
CU = fg(CU_MINE, "CL")
SMELT = fg(NI_SMELT, "ID")
STEAM = fg(NI_STEAM, "ID")
AL = fg(AL_INGOT, "RER")
ELYSIS = fg(ELECTROLYSIS, "RER")

# Energy contents (kWh per unit) and model variables
KWH = ENERGY_DENSITIES_KWH
KWH_PER_MJ = KWH["electricity"]["megajoule"]
MJ_PER_KWH = model_var("MJ_PER_KWH")
TRUCK_KWH_PER_L_DIESEL = model_var("MINING_TRUCKS_DIESEL_TO_ELECTRICITY")
FUEL_HEAT_EFF = model_var("FUEL_HEAT_EFFICIENCY")
ELEC_HEAT_EFF = model_var("ELECTRIC_HEAT_EFFICIENCY")
ANODE_ELEC_RATIO = model_var("LOW_CONSUMABLE_ANODE_ELECTRICITY_RATIO")
WATER_KG_PER_M3 = WATER_DENSITY


def diesel_kg_to_kwh(kg: float) -> float:
    """Electricity replacing diesel: kg -> liter -> kWh of an electric truck."""
    return kg * KWH["diesel"]["kilogram"] / KWH["diesel"]["liter"] * TRUCK_KWH_PER_L_DIESEL


def diesel_mj_to_kwh(mj: float) -> float:
    """Electricity replacing diesel: MJ -> liter -> kWh of an electric truck."""
    return mj * KWH_PER_MJ / KWH["diesel"]["liter"] * TRUCK_KWH_PER_L_DIESEL


def fuel_mj(fuel: str, unit: str, amount: float) -> float:
    """Energy content in MJ of a fuel amount."""
    return amount * KWH[fuel][unit] / KWH_PER_MJ


def emission(fuel: str, flow: str) -> float:
    """IPCC combustion emission factor in kg per MJ of fuel."""
    return FUEL_EMISSION_FACTORS[fuel][flow.lower()]


# Combustion emissions avoided per kg of diesel
DIESEL_MJ_PER_KG = fuel_mj("diesel", "kilogram", 1.0)
DIESEL_CO2 = emission("diesel", CO2)

# Ore grade: exchanges scale with E(1%) / E(2%) = 0.5 ** b; land use, in-ground resources and
# residues (config/ore_grade_flows.yml) scale with the generic relation (b = -1); the in-ground
# flow of the target metal (resource_metals) scales with the ore grade itself (b = 1)
ORE_GRADE_VARIABLES = {
    "copper": "COPPER",
    "nickel sulfide": "NICKEL_SULFIDES",
    "nickel laterite": "NICKEL_LATERITE",
    "lithium spodumene": "LITHIUM_SPODUMENE",
    "lead": "LEAD",
    "zinc": "ZINC",
    "gold": "GOLD",
    "manganese": "MANGANESE",
}
ORE = {
    material: 0.5 ** model_var(f"{variable}_ORE_GRADE_ENERGY_RELATION")[1]
    for material, variable in ORE_GRADE_VARIABLES.items()
}
ORE_MASS = 0.5 ** model_var("ORE_GRADE_GENERIC_RELATION")[1]
ORE["other"] = ORE_MASS
ORE_METAL = 0.5 ** model_var("ORE_GRADE_METAL_RELATION")[1]


def _scaled(activity: str, location: str, factor: float) -> dict:
    """Every exchange of an fg_test activity multiplied by factor."""
    return {
        (activity, location, name): amount * factor
        for name, amount in fg(activity, location).items()
    }


def _scaled_ore_grade(
    activity: str,
    location: str,
    factor: float,
    ore_scaled: set[str],
    metals: set[str] = frozenset(),
    unchanged: set[str] = frozenset(),
) -> dict:
    """Ore grade: ore_scaled exchanges scale with ORE_MASS, metals with ORE_METAL, unchanged
    stay, all others scale with factor."""
    changes = {}
    for name, amount in fg(activity, location).items():
        if name in unchanged:
            continue
        scale = ORE_MASS if name in ore_scaled else ORE_METAL if name in metals else factor
        changes[(activity, location, name)] = amount * scale
    return changes


def _combustion_cut(
    site: dict[str, float], fuels: list[tuple[str, str, float]], flow: str
) -> float:
    """Biosphere flow of an activity minus the combustion emissions of the replaced fuels.

    fuels: (fuel, unit, replaced amount) per replaced fuel exchange.
    """
    return site[flow] - sum(
        fuel_mj(f, unit, amount) * emission(f, flow) for f, unit, amount in fuels
    )


# Fuels replaced by the energy parameters (fuel, unit, replaced amount)
MINE_DIESEL = [("diesel", "kilogram", MINE_ID[DIESEL] * D)]
SMELT_DIESEL = [("diesel", "kilogram", SMELT[DIESEL] * D)]
SMELT_H2_FUELS = [
    ("natural gas", "cubic meter", SMELT[NG_HP] * D),
    ("heavy fuel oil", "kilogram", SMELT[HFO] * D),
]
LPG_BURNED = CONC[LPG] * FUEL_HEAT_EFF * D / ELEC_HEAT_EFF  # kg LPG whose heat is electrified


EXPECTED_CHANGES: dict[str, dict[tuple[str, str, str], float]] = {
    ############################################ Ore grade ############################################
    # Every non-production exchange of the material's mining/concentration activities.
    "ore grade copper": _scaled_ore_grade(
        CU_MINE,
        "CL",
        ORE["copper"],
        {OVERBURDEN, LAND, GANGUE},
        metals={CU_RESOURCE},
        unchanged={SILVER},
    ),
    "ore grade nickel laterite": {
        **_scaled(NI_MINING, "ID", ORE["nickel laterite"]),
        **_scaled(NI_MINING, "NC", ORE["nickel laterite"]),
        **_scaled_ore_grade(NI_CONC, "ID", ORE["nickel laterite"], {TAILINGS, NON_SULFIDIC}),
    },
    **{
        f"ore grade {material}": _scaled(activity, "GLO", ORE[material])
        for material, activity in ORE_GRADE_TARGETS.items()
        if material not in ("lead", "gold")
    },
    "ore grade lead": _scaled_ore_grade(
        ORE_GRADE_TARGETS["lead"], "GLO", ORE["lead"], set(), metals={PB_RESOURCE, ZN_RESOURCE}
    ),
    "ore grade gold": _scaled_ore_grade(
        ORE_GRADE_TARGETS["gold"],
        "GLO",
        ORE["gold"],
        {GANGUE, TAILINGS},
        metals={AU_RESOURCE},
        unchanged={SILVER},
    ),
    ########################################## New technology ##########################################
    "mine electrification": {
        # Ni mining ID: diesel (kg) and building-machine diesel (MJ) cut; electricity of both is
        # added to the existing medium voltage exchange. Only the kg diesel cuts combustion
        # emissions; the building machine gets the battery electric machine instead.
        (NI_MINING, "ID", DIESEL): MINE_ID[DIESEL] * (1 - D),
        (NI_MINING, "ID", DIESEL_BM): MINE_ID[DIESEL_BM] * (1 - D),
        (NI_MINING, "ID", ELEC_MV): MINE_ID[ELEC_MV]
        + diesel_kg_to_kwh(MINE_ID[DIESEL] * D)
        + diesel_mj_to_kwh(MINE_ID[DIESEL_BM] * D),
        (NI_MINING, "ID", BATTERY_MACHINE): diesel_mj_to_kwh(MINE_ID[DIESEL_BM] * D),
        (NI_MINING, "ID", CO2): _combustion_cut(MINE_ID, MINE_DIESEL, CO2),
        (NI_MINING, "ID", CH4): _combustion_cut(MINE_ID, MINE_DIESEL, CH4),
        (NI_MINING, "ID", N2O): _combustion_cut(MINE_ID, MINE_DIESEL, N2O),
        # Ni mining NC has no electricity exchange: a new high voltage market group is added.
        (NI_MINING, "NC", DIESEL): MINE_NC[DIESEL] * (1 - D),
        (NI_MINING, "NC", ELEC_HV_GROUP): diesel_kg_to_kwh(MINE_NC[DIESEL] * D),
        (NI_MINING, "NC", CO2): MINE_NC[CO2] - MINE_NC[DIESEL] * D * DIESEL_MJ_PER_KG * DIESEL_CO2,
        # Copper: electricity goes to the existing high voltage exchange.
        (CU_MINE, "CL", DIESEL): CU[DIESEL] * (1 - D),
        (CU_MINE, "CL", ELEC_HV): CU[ELEC_HV] + diesel_kg_to_kwh(CU[DIESEL] * D),
        (CU_MINE, "CL", CO2): CU[CO2] - CU[DIESEL] * D * DIESEL_MJ_PER_KG * DIESEL_CO2,
    },
    "electrification of equipment": {
        (NI_SMELT, "ID", DIESEL): SMELT[DIESEL] * (1 - D),
        (NI_SMELT, "ID", ELEC_MV): SMELT[ELEC_MV] + diesel_kg_to_kwh(SMELT[DIESEL] * D),
        (NI_SMELT, "ID", CO2): _combustion_cut(SMELT, SMELT_DIESEL, CO2),
        (NI_SMELT, "ID", CH4): _combustion_cut(SMELT, SMELT_DIESEL, CH4),
        (NI_SMELT, "ID", N2O): _combustion_cut(SMELT, SMELT_DIESEL, N2O),
    },
    "low T heat electrification": {
        (NI_CONC, "ID", LFO_HEAT): CONC[LFO_HEAT] * (1 - D),
        (NI_CONC, "ID", LPG): CONC[LPG] * (1 - D),
        # LFO heat is already heat (MJ); LPG fuel (kg) first gets the fuel boiler efficiency.
        (NI_CONC, "ID", ELEC_MV): CONC[ELEC_MV]
        + CONC[LFO_HEAT] * D / ELEC_HEAT_EFF * KWH_PER_MJ
        + LPG_BURNED * KWH["liquefied petroleum gas"]["kilogram"],
        # Only the kg fuel (LPG) cuts combustion CO2.
        (NI_CONC, "ID", CO2): _combustion_cut(
            CONC, [("liquefied petroleum gas", "kilogram", LPG_BURNED)], CO2
        ),
    },
    "high T heat generation via H2": {
        # Heat in MJ -> hydrogen turbine heat; fuels in m3 / kg -> hydrogen of the same energy.
        (NI_SMELT, "ID", NG_HEAT): SMELT[NG_HEAT] * (1 - D),
        (NI_SMELT, "ID", H2_HEAT): SMELT[NG_HEAT] * D,
        (NI_SMELT, "ID", NG_HP): SMELT[NG_HP] * (1 - D),
        (NI_SMELT, "ID", HFO): SMELT[HFO] * (1 - D),
        (NI_SMELT, "ID", HYDROGEN): sum(
            amount * KWH[fuel][unit] for fuel, unit, amount in SMELT_H2_FUELS
        )
        / KWH["hydrogen"]["kilogram"],
        # Natural gas and heavy fuel oil combustion emissions cut.
        (NI_SMELT, "ID", CO2): _combustion_cut(SMELT, SMELT_H2_FUELS, CO2),
        (NI_SMELT, "ID", CH4): _combustion_cut(SMELT, SMELT_H2_FUELS, CH4),
        (NI_SMELT, "ID", N2O): _combustion_cut(SMELT, SMELT_H2_FUELS, N2O),
    },
    "steam via heat pump": {
        # kg steam -> heat pump steam; MJ and kWh steam (and heat from steam) -> heat pump heat,
        # summed on one exchange. The steam turbine (unit) is left alone.
        (NI_STEAM, "ID", STEAM_KG): STEAM[STEAM_KG] * (1 - D),
        (NI_STEAM, "ID", HP_STEAM): STEAM[STEAM_KG] * D,
        (NI_STEAM, "ID", STEAM_MJ): STEAM[STEAM_MJ] * (1 - D),
        (NI_STEAM, "ID", STEAM_KWH): STEAM[STEAM_KWH] * (1 - D),
        (NI_STEAM, "ID", STEAM_DISTRICT): STEAM[STEAM_DISTRICT] * (1 - D),
        (NI_STEAM, "ID", HP_HEAT): (
            STEAM[STEAM_MJ] + STEAM[STEAM_DISTRICT] + STEAM[STEAM_KWH] * MJ_PER_KWH
        )
        * D,
    },
    "tailings bioleaching": {
        (NI_CONC, "ID", TAILINGS): CONC[TAILINGS] * (1 - D),
        (NI_CONC, "ID", BIOLEACHING): CONC[TAILINGS] * D,
    },
    "tailings backfilling": {
        (NI_CONC, "ID", TAILINGS): CONC[TAILINGS] * (1 - D),
        # both tailings flows end up in the same backfilling exchange
        (NI_CONC, "ID", BACKFILLING): (CONC[TAILINGS] + CONC[NON_SULFIDIC]) * D,
        # non-sulfidic tailings are backfilled too (bioleaching leaves them alone)
        (NI_CONC, "ID", NON_SULFIDIC): CONC[NON_SULFIDIC] * (1 - D),
    },
    "H2 plasma reduction FeNi": {
        # Only the FeNi route; the NiO RKEF route is untouched.
        (FENI_ROUTE, "ID", RKEF): FG[FENI_ROUTE, "ID", RKEF] * (1 - D),
        (FENI_ROUTE, "ID", HPSR): FG[FENI_ROUTE, "ID", RKEF] * D,
    },
    "low consumable anode use": {
        # The ingot gets the anode usage per kg Al electrolysed; the supplying electrolysis
        # activity is scaled once. "Coal ingot production" (alias decoy) is untouched.
        (AL_INGOT, "RER", ANODE): AL[ANODE] * (1 - D),
        (AL_INGOT, "RER", ANODE_USAGE): AL[ELECTROLYSIS] * D,
        (ELECTROLYSIS, "RER", ELEC_MV): ELYSIS[ELEC_MV] * (1 + D * (ANODE_ELEC_RATIO - 1)),
        (ELECTROLYSIS, "RER", CO2): ELYSIS[CO2] * (1 - D),
        # An electrolysis activity holding the anode itself is its own electrolysis: it gets the
        # anode usage per kg of Al produced, and its electricity and CO2 are scaled.
        (HALL_HEROULT, "RER", ANODE): FG[HALL_HEROULT, "RER", ANODE] * (1 - D),
        (HALL_HEROULT, "RER", ANODE_USAGE): D,  # production amount 1
        (HALL_HEROULT, "RER", ELEC_MV): FG[HALL_HEROULT, "RER", ELEC_MV]
        * (1 + D * (ANODE_ELEC_RATIO - 1)),
        (HALL_HEROULT, "RER", CO2): FG[HALL_HEROULT, "RER", CO2] * (1 - D),
    },
    ######################################## Process efficiency ########################################
    "energy efficiency M/C": {
        (NI_MINING, "ID", DIESEL): MINE_ID[DIESEL] * (1 - D),
        (NI_MINING, "ID", DIESEL_BM): MINE_ID[DIESEL_BM] * (1 - D),
        (NI_MINING, "ID", ELEC_MV): MINE_ID[ELEC_MV] * (1 - D),
        (NI_MINING, "NC", DIESEL): MINE_NC[DIESEL] * (1 - D),
        (NI_CONC, "ID", LFO_HEAT): CONC[LFO_HEAT] * (1 - D),
        (NI_CONC, "ID", LPG): CONC[LPG] * (1 - D),  # matched by "petrol" (liquefied petroleum gas)
        (NI_CONC, "ID", ELEC_MV): CONC[ELEC_MV] * (1 - D),
        # Copper matches mining AND concentration but is scaled once.
        (CU_MINE, "CL", ELEC_HV): CU[ELEC_HV] * (1 - D),
        (CU_MINE, "CL", DIESEL): CU[DIESEL] * (1 - D),
    },
    "energy efficiency P/R": {
        # Default 0.2, scenario 0.7 -> applied value 0.5.
        (NI_SMELT, "ID", COAL_HEAT): SMELT[COAL_HEAT] * (1 - D),
        (NI_SMELT, "ID", NG_HP): SMELT[NG_HP] * (1 - D),
        (NI_SMELT, "ID", NG_HEAT): SMELT[NG_HEAT] * (1 - D),
        (NI_SMELT, "ID", HFO): SMELT[HFO] * (1 - D),
        (NI_SMELT, "ID", DIESEL): SMELT[DIESEL] * (1 - D),
        (NI_SMELT, "ID", ELEC_MV): SMELT[ELEC_MV] * (1 - D),
        (RKEF, "ID", ELEC_MV): FG[RKEF, "ID", ELEC_MV] * (1 - D),
        (NIO_RKEF, "ID", ELEC_MV): FG[NIO_RKEF, "ID", ELEC_MV] * (1 - D),
        (ANODE, "RER", ELEC_MV): FG[ANODE, "RER", ELEC_MV] * (1 - D),
        (ELECTROLYSIS, "RER", ELEC_MV): ELYSIS[ELEC_MV] * (1 - D),
        # "steam" (and "heat") match every steam exchange, whatever its unit.
        **{
            (NI_STEAM, "ID", name): STEAM[name] * (1 - D)
            for name in (STEAM_KG, STEAM_MJ, STEAM_KWH, STEAM_DISTRICT, STEAM_TURBINE)
        },
        # Combined-stage activities get P/R only (the M/C specs do not list them).
        **{(a, "ID", COMPRESSED_AIR): fg(a, "ID")[COMPRESSED_AIR] * (1 - D) for a in COMBINED},
    },
    "material efficiency M/C": {
        (NI_CONC, "ID", LIME): CONC[LIME] * (1 - D),
        (NI_CONC, "ID", CHEMICAL): CONC[CHEMICAL] * (1 - D),
        # Sulfuric acid matches "sulfur" AND "acid" but is scaled once.
        (CU_MINE, "CL", SULFURIC): CU[SULFURIC] * (1 - D),
    },
    "material efficiency P/R": {
        (NI_SMELT, "ID", COKE): SMELT[COKE] * (1 - D),
        (NI_SMELT, "ID", HARD_COAL): SMELT[HARD_COAL] * (1 - D),
        (NI_SMELT, "ID", COAL_GAS): SMELT[COAL_GAS] * (1 - D),  # "coal"
        (NI_SMELT, "ID", COAL_HEAT): SMELT[COAL_HEAT] * (1 - D),  # "coal"
        (NI_SMELT, "ID", SULFURIC): SMELT[SULFURIC] * (1 - D),
        # Ecoinvent's steam name contains "chemical" ("... in chemical industry").
        (NI_STEAM, "ID", STEAM_KG): STEAM[STEAM_KG] * (1 - D),
        **{(a, "ID", LIME): fg(a, "ID")[LIME] * (1 - D) for a in COMBINED},
    },
    "recovery efficiency M/C": {
        # Everything except production of all mining/concentration activities, emissions too.
        **_scaled(NI_MINING, "ID", 1 - D),
        **_scaled(NI_MINING, "NC", 1 - D),
        **_scaled(NI_CONC, "ID", 1 - D),
        **_scaled(CU_MINE, "CL", 1 - D),
        **_scaled(FENI_ROUTE, "ID", 1 - D),  # "mining" in the route name
        **_scaled(NIO_ROUTE, "ID", 1 - D),
        **{
            key: amount
            for a in ORE_GRADE_TARGETS.values()
            for key, amount in _scaled(a, "GLO", 1 - D).items()
        },
    },
    "recovery efficiency P/R": {
        **_scaled(NI_SMELT, "ID", 1 - D),
        **_scaled(RKEF, "ID", 1 - D),
        **_scaled(NIO_RKEF, "ID", 1 - D),
        **_scaled(ANODE, "RER", 1 - D),
        **_scaled(ELECTROLYSIS, "RER", 1 - D),
        **_scaled(NI_STEAM, "ID", 1 - D),
        **{key: amount for a in COMBINED for key, amount in _scaled(a, "ID", 1 - D).items()},
    },
    ######################################### Material inputs #########################################
    "water circularity": {
        # Tap water (kg) and water withdrawal (m3) cut; the "Water" emission to air is not
        # touched. The recovered water of both lands on one slurry dewatering exchange (m3).
        (NI_MINING, "ID", TAP_WATER): MINE_ID[TAP_WATER] * (1 - D),
        (NI_MINING, "ID", WATER_RESOURCE): MINE_ID[WATER_RESOURCE] * (1 - D),
        (NI_MINING, "ID", SLURRY_WATER): MINE_ID[TAP_WATER] * D / WATER_KG_PER_M3
        + MINE_ID[WATER_RESOURCE] * D,
    },
    "water source": {
        # As water circularity, but the substitute (desalinated tap water) is in kg.
        (NI_MINING, "ID", TAP_WATER): MINE_ID[TAP_WATER] * (1 - D),
        (NI_MINING, "ID", WATER_RESOURCE): MINE_ID[WATER_RESOURCE] * (1 - D),
        (NI_MINING, "ID", RO_WATER): MINE_ID[TAP_WATER] * D
        + MINE_ID[WATER_RESOURCE] * D * WATER_KG_PER_M3,
    },
    "biobased reductant": {
        # Coke (MJ -> kg via its energy content) and hard coal (kg) cut; coal gas and coal heat
        # excluded.
        (NI_SMELT, "ID", COKE): SMELT[COKE] * (1 - D),
        (NI_SMELT, "ID", HARD_COAL): SMELT[HARD_COAL] * (1 - D),
        (NI_SMELT, "ID", BIOCARBON): SMELT[COKE]
        * D
        * KWH["coke"]["megajoule"]
        / KWH["coke"]["kilogram"]
        + SMELT[HARD_COAL] * D,
    },
    ########################################## Energy inputs ##########################################
    "on-site renewable electricity": {
        (NI_MINING, "ID", ELEC_MV): MINE_ID[ELEC_MV] * (1 - D),
        (NI_MINING, "ID", ONSITE_ELEC): MINE_ID[ELEC_MV] * D,
        (NI_CONC, "ID", ELEC_MV): CONC[ELEC_MV] * (1 - D),
        (NI_CONC, "ID", ONSITE_ELEC): CONC[ELEC_MV] * D,
        (CU_MINE, "CL", ELEC_HV): CU[ELEC_HV] * (1 - D),
        (CU_MINE, "CL", ONSITE_ELEC): CU[ELEC_HV] * D,
    },
}
