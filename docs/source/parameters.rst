Parameters Documentation
=========================

Overview
--------

Parameters are the core mechanism for modifying life cycle inventory data in the mineral supply chain model. Each parameter corresponds to a specific change of activities or exchanges in the database and is implemented as a handler function in the ``lci_model.transform.handlers`` module.

All parameter handlers follow a standard interface and are registered using the ``@register_handler`` decorator. Handler functions receive:

- **activity** (Dict): The activity being modified
- **exchange** (Dict): The specific exchange being processed
- **activities** (List[Dict]): The complete database
- **parameter_value** (float): The parameter value to apply
- **parameter_default_value** (float): The default parameter value (used to calculate relative changes)
- **bg_db** (str): Background database name

The handler functions modify the activity or exchange in place.

The file ``lci_model/config/parameter_mapping.yml`` specifies to which raw material/mineral/metal, which stage (mining, concentration, purification, or refining), and which exchange the parameter applies to. The expected parameter name in the parameter excels is also specified in this file.



Available Parameters
--------------------

Ore Grade
^^^^^^^^^

Based on energy to ore grade relations from literature, the energy for a default ore grade value and a scenario ore grade value is calculated. 
This allows to calculate the relative change in energy requirement for the scenario. The relative change is then applied to scale the exchanges of the activities.

Ore Grade Copper
~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade copper"``)

Adjusts all exchanges in copper mining and concentration activities based on the ore grade-energy relationship taken from 
Van der Voet et al. (2016), who base their analysis on Northey et al. (2014) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for copper ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade copper"
- **Applies to:**

  - Copper
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - all


Ore Grade Nickel Sulfide
~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade nickel sulfides"``)

Adjusts all exchanges in nickel sulfide mining and concentration activities based on the ore grade-energy relationship taken from 
Van der Voet et al. (2016), who base their analysis on Norgate and Jahanshahi (2006) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for nickel sulfide ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade nickel sulfide"
- **Applies to:**

  - Nickel sulfide
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - "all"


Ore Grade Nickel Laterite
~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade nickel laterite"``)

Adjusts all exchanges in nickel laterite mining and concentration activities based on the ore grade-energy relationship taken from 
Van der Voet et al. (2016), who base their analysis on Norgate and Jahanshahi (2006) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for nickel laterite ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade nickel laterite"
- **Applies to:**

  - Nickel laterite
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - "all"


Ore Grade Lithium Spodumene
~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade lithium spodumene"``)

Adjusts all exchanges in lithium spodumene mining and concentration activities based on the ore grade-energy relationship taken from 
Manjong et al. (2021), who base their analysis on Valero and Valero (2014) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for lithium spodumene ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade lithium spodumene"
- **Applies to:**

  - Lithium spodumene
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - "all"


Ore Grade Lead
~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade lead"``)

Adjusts all exchanges in lead mining and concentration activities based on the ore grade-energy relationship taken from 
Van der Voet et al. (2016), who base their analysis on Valero and Valero (2014) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for lead ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade lead"
- **Applies to:**

  - Lead
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - "all"


Ore Grade Zinc
~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade zinc"``)

Adjusts all exchanges in zinc mining and concentration activities based on the ore grade-energy relationship taken from 
Calvo et al. (2016) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for zinc ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade zinc"
- **Applies to:**

  - Zinc
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - "all"


Ore Grade Gold
~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade gold"``)

Adjusts all exchanges in gold mining, concentration, and purification activities based on the ore grade-energy relationship taken from 
Calvo et al. (2016) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for gold ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade gold"
- **Applies to:**

  - Gold
  - Mining, concentration, and purification stages

- **Exchanges modified (if exchange name contains):**

  - "all"


Ore Grade Manganese
~~~~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade manganese"``)

Adjusts all exchanges in manganese mining and concentration activities based on the ore grade-energy relationship taken from 
Manjong et al. (2021), who base their analysis on Valero et al. (2011) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value for manganese ore (same unit basis as the default ore grade)
- **Effect**: Scales all exchange amounts using the relative change in energy demand calculated from the ore grade - energy function

- **Expected parameter name in parameter excels:** "ore grade manganese"
- **Applies to:**

  - Manganese
  - Mining and concentration stages

- **Exchanges modified (if exchange name contains):**

  - "all"


New Technology
^^^^^^^^^^^^^^

Mine Electrification
~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_mine_electrification()``

Reduces diesel consumption in mining and concentration operations by replacing it with electricity, based on battery-electric truck technology. 
Ratio diesel to electricity equivalent based on Balboa-Espinoza et al., 2023 (see :doc:`references`).

- **Parameter Value**: Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces diesel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity based on 72 kWh/eff.h for electric trucks vs 50 L/eff.h for diesel trucks (Balboa-Espinoza et al., 2023). If the dataset modelled the mining trucks (i.e., diesel burned in building machines) then a heavy duty battery electric truck is added as proxy for a battery electric mining truck.

- **Expected parameter name in parameter excels:** "mine electrification"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"diesel\"


Electrification of Equipment
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_electrification_of_equipment()``

Reduces diesel consumption for equipment in purification and refining stages by replacing it with electricity. This parameter uses the same logic as mine electrification but applies to diesel powered equipment in purification and refining stages. The diesel to electricity conversion is based on the same ratio as for mining trucks (Balboa-Espinoza et al., 2023), assuming similar energy use patterns for equipment.

- **Parameter Value**: Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces diesel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity

- **Expected parameter name in parameter excels:** "electrification of equipment"
- **Applies to:**

  - Purification and refining stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"diesel\"


Thermal Process Electrification
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_thermal_process_electrification()``

Electrifies thermal processes by replacing heat from fuel boilers or industrial heat sources with electric heating. Electric boilers and resistance furnaces are assumed to have 99% efficiency compared to 82% for fuel boilers (Schoeneberger et al., 2022; Frauenhofer ISI, 2024) (see :doc:`references`).
We assume here that thermal processes that can be fully electrified are boilers and auxiliar/start-up heat sources for furnaces. These are typically operated on light fuel oil or liquified petroleum gas. Boilers can be electrified and pre-furnace heaters can be electrified using resistance furnaces (Frauenhofer ISI, 2024).

- **Parameter Value**: Fraction of thermal energy to be electrified (e.g., 0.5 for 50% electrification)
- **Effect**: Reduces heat/fuel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity based on efficiency conversions (99% for electric heating vs 82% for fuel boilers)

- **Expected parameter name in parameter excels:** "thermal process electrification"
- **Applies to:**

  - All stages (mining, concentration, purification, refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"light fuel oil\"
  - \"liquefied petroleum gas\"


Bioleaching
~~~~~~~~~~~

**Handler:** ``apply_bioleaching()``

Applies bioleaching treatment to tailings in mining and concentration stages as an alternative processing method.

- **Parameter Value**: Fraction of tailings to be treated with bioleaching
- **Expected parameter name in parameter excels:** "bioleaching"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"tailing\" (targeting sulphidic tailings)


Tailings Management
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_tailings_management()``

Manages tailings by replacing them with backfilled material, reducing the volume of tailings that need to be stored or disposed of.
We assume only backfilling as an alternative tailings management strategy as identified in KLimt et al., 2025 (see :doc:`references`).

- **Parameter Value**: Fraction of tailings to be managed with backfilling
- **Effect**: Reduces tailings exchange by multiplying by (1 - parameter_value), and adds equivalent of tailings managed by backfilling.

- **Expected parameter name in parameter excels:** "tailings management"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"sulfidic tailings\"


Process Efficiency
^^^^^^^^^^^^^^^^^^

Energy Efficiency
~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_energy_efficiency()``

Reduces energy use in technosphere exchanges through improved efficiency measures.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in energy use)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

- **Expected parameter name in parameter excels:** "energy efficiency"
- **Applies to:**

  - All stages (mining, concentration, purification, refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"heat\"
  - \"electricity\"
  - \"natural gas\"
  - \"diesel\"
  - \"fuel oil\"
  - \"gasoline\"
  - \"petrol\"
  - \"steam\"
  - \"compressed air\"


Material Efficiency
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_material_efficiency()``

Reduces material use in technosphere exchanges through improved efficiency measures.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in material use)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

- **Expected parameter name in parameter excels:** "material efficiency"
- **Applies to:**

  - All stages (mining, concentration, purification, refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"lime\"
  - \"magnesium\"
  - \"sulfur\"
  - \"acid\"
  - \"coal\"
  - \"coke\"
  - \"argon\"
  - \"sodium\"
  - \"chemical\"
  - \"chloride\"
  - \"peroxide\"
  - \"hydroxide\"
  - \"ammonia\"
  - \"ammonium\"
  - \"hydrogen\"
  - \"silica\"
  - \"silicon\"


Material Inputs
^^^^^^^^^^^^^^^

Water Circularity
~~~~~~~~~~~~~~~~~

**Handler:** ``apply_water_circularity()``

Reduces water use in biosphere exchanges through improved water recycling and circularity measures.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in water use)
- **Effect**: Reduces water input amounts by multiplying by (1 - parameter_value)

- **Expected parameter name in parameter excels:** "water circularity"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"water\"


Reductant Substitution
~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_reductant_substitution()``

Substitutes a fraction of the primary reductant (coke) with hydrogen in purification and refining processes.

- **Parameter Value**: Fraction of reductant to substitute (e.g., 0.3 for 30% substitution of coke with hydrogen)
- **Effect**: Reduces coke exchange by multiplying by (1 - parameter_value), and adds equivalent hydrogen based on energy content conversion

- **Expected parameter name in parameter excels:** "reductant substitution"
- **Applies to:**

  - Purification and refining stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"coke\"


Energy Inputs
^^^^^^^^^^^^^

On-Site Renewable Energy
~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_on_site_renewable_energy()``

Reduces grid electricity consumption by replacing it with on-site renewable energy generation. Renewable energy is assumed to be 50% solar and 50% wind, with energy stored in batteries (preferring LFP, over NMC955, over NMC811 chemistry).

- **Parameter Value**: Fraction of grid electricity to be replaced by on-site renewables (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces grid electricity exchange by multiplying by (1 - parameter_value), and adds renewable generation and battery storage

- **Expected parameter name in parameter excels:** "on-site renewable energy"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"electricity\"