Parameters Documentation
=========================

Parameter Template and Configuration
-------------------------------------

A blank parameter template is available at:

.. code-block:: text

   simpl_minerals/config/parameter_template_blank.xlsx

Use this template to define your parameter assumptions for each scenario. The template should include:

- A **"parameters" column** listing the parameters to be modified (expected names can be found in the ``parameter_mapping.yml`` file)
- A **"location" column** specifying the ecoinvent dataset location to which the parameter applies (blank or "global" is assumed to apply to all locations). A parameter can be listed in several rows with different locations (e.g. one row for ``ID`` and one for ``NC``); listing it twice for the same location raises an error. When rows overlap (e.g. a global row and an ``ID`` row), the first matching row is applied to an exchange.
- A **"default" column** with the parameter values already embodied in the input inventories. For ore grade parameters it is mandatory and used to calculate relative changes. For all other parameters the model applies the difference between scenario value and default (a blank default counts as 0). Scenario values below the default are not supported: they are not applied and a warning is printed. This only applies to Excel input; IAM values are applied as absolute values.
- One or multiple **scenario columns** listing the parameter values for each scenario (e.g., "base", "2050_low", "2050_high")

Parameter names that are not defined in ``parameter_mapping.yml`` are ignored with a printed warning, so a typo or an outdated name does not go unnoticed. An ore-grade parameter with a scenario value but without a default ore grade raises an error.

Additionally, the following configuration file ``parameter_mapping.yml`` define to which raw material/mineral/metal, which stage (mining, concentration, purification, or refining), and which exchange the parameter applies to. The expected parameter name in the parameter excels is also specified in this file.

When the model is called from within premise (i.e., using IAM variables to find parameter assumptions), the mapping between IAM variabels and parameters is defined in the ``iam_variable_mapping.yml`` file.

Selecting Activities and Exchanges
----------------------------------

Each parameter in ``parameter_mapping.yml`` selects activities by ``material`` and ``stage`` and exchanges by ``names_included`` / ``names_excluded`` within ``technosphere``, ``biosphere`` or ``production`` blocks. All matching is a case-insensitive substring test on the activity or exchange name.

- A ``stage`` that is a configured stage key (e.g. ``"mining"``, see ``mineral_dataset_naming_convention.yml``) matches any of its aliases (e.g. ``"[M]"``). Any other ``stage`` text is used literally as a filter on activity names, which allows targeting specific datasets (e.g. ``stage: "Al ingot production"``).
- ``"all"`` is a wildcard for material, stage and flow name.
- Stage and flow selectors can combine terms: ``" + "`` (with spaces) means AND, ``" | "`` (with spaces) means OR and binds tighter than AND. A ``+`` without spaces (e.g. ``"[P+R]"``) is part of a term. Stage keys inside a combination still expand to their aliases.
- ``technosphere`` and ``biosphere`` blocks only match exchanges of that type, so the production exchange of an activity is never selected, even if its name matches.
- ``categories_included`` (optional, in a typed block) restricts matching to exchanges whose top-level category is listed, e.g. ``categories_included: ["natural resource"]`` selects water withdrawal but not water emissions to air or water.
- ``share_group`` (optional, per parameter) marks parameters that split the same original flow, e.g. tailings bioleaching and tailings backfilling. Their shares always refer to the original flow, independent of their order in the mapping: 0.5 bioleaching + 0.5 backfilling leaves no tailings impoundment. Their scenario values must sum to at most 1 per location. Substitutes added by one member are excluded from the others with ``names_excluded``.

Example (used by the "H2 plasma reduction FeNi" parameter):

.. code-block:: yaml

   stage: "FeNi production | ferronickel production + RKEF | rotary-kiln electric furnace"
   technosphere:
     names_included: ["FeNi | ferronickel + RKEF | rotary-kiln electric furnace"]

The stage selects activities whose name contains ("FeNi production" OR "ferronickel production") AND ("RKEF" OR "rotary-kiln electric furnace"). Terms are literal substrings, so "rotary kiln" (without the hyphen) would not match "Rotary-Kiln Electric Furnace".

Overview
--------

Parameters are the core mechanism for modifying life cycle inventory data in the mineral supply chain model. Each parameter corresponds to a specific change of activities or exchanges in the database and is implemented as a handler function in the ``simpl_minerals.transform.handlers`` module.

All parameter handlers follow a standard interface and are registered using the ``@register_handler`` decorator. Handler functions receive:

- **activity** (Dict): The activity being modified
- **exchange** (Dict): The specific exchange being processed
- **activities** (List[Dict]): The complete database
- **parameter_value** (float): The parameter value to apply
- **parameter_default_value** (float): The default parameter value (used to calculate relative changes)
- **bg_db** (str): Background database name

The handler functions modify the activity or exchange in place.

The file ``simpl_minerals/config/parameter_mapping.yml`` specifies to which raw material/mineral/metal, which stage (mining, concentration, purification, or refining), and which exchange the parameter applies to. The expected parameter name in the parameter excels is also specified in this file.

All model variables (e.g., ore grade-energy equation variables, electrification conversion factors, etc.) used in the parameter handlers are defined in the ``simpl_minerals/config/model_variables.yml`` file.


Available Parameters
--------------------

Ore Grade
^^^^^^^^^

Based on energy to ore grade relations from literature, the energy for a default ore grade value and a scenario ore grade value is calculated. 
This allows to calculate the relative change in energy requirement for the scenario. The relative change is then applied to scale the exchanges of the activities.
Eventhouhg the ore grade relation are based on energy, the scaling is applied to all exchanges in the activities as ore grade effects material use as well (Magdalena et al., 2021).
This assumes that the relative change in energy demand due to ore grade decline can be used as a proxy for the relative change in all inputs of the activities, which is a common approach in LCA studies to model ore grade decline (e.g., Harpprecht et al., 2021; Manjong et al., 2021; Van der Voet et al., 2016) (see :doc:`references`).


- **Modelling limitiations**:
  - Energy ore grade relations are based on a limited number of case studies and may not be representative for all mining and concentration activities.
  - The scaling assumes that the relative change in energy demand due to ore grade decline can be used as a proxy for the relative change in all inputs of the activities, while not all inputs might be affected in the same way by ore grade decline (e.g., tailings generation might follow a linear not exponential relation with ore grade decline).

Ore Grade Copper
~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade copper"``)

Adjusts all exchanges in copper mining and concentration activities based on the ore grade-energy relationship taken from 
Van der Voet et al. (2016), who base their analysis on Northey et al. (2014) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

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
If the dataset modelled the mining trucks as "diesel burned in building machines" then a proxy inventory is added for "electricity, used in buildinge machine" (to be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`) based on data from Balboa-Espinoza et al. (2023) and Dai et al. (2018) (see :doc:`references`).
The handler assumes that fossil fuel mining trucks consume diesel as petrol or gasoline are not common.

- **Parameter Value**: Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces diesel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity based on 72 kWh/eff.h for electric trucks vs 50 L/eff.h for diesel trucks (Balboa-Espinoza et al., 2023). If the dataset modelled the mining trucks (i.e., diesel burned in building machines) then a heavy duty battery electric truck is added as proxy for a battery electric mining truck.

- **Expected parameter name in parameter excels:** "mine electrification"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"diesel\"

- **Modelling limitiations**:
  - The parameter is based on efficiencies of battery electric mining trucks of one case study, and may not be representative for other battery electric trucks or other electrification technologies (e.g., trolley assist systems).
  - The proxy used to model the mining truck may not be representative for all mining truck sizes.
  - •	The efficiencies of haul trucks might not apply to other diesel powered equipment at site (e.g., excavators). 

Electrification of Equipment
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_electrification_of_equipment()``

Reduces diesel consumption for equipment in purification and refining stages by replacing it with electricity.
This parameter uses the same logic as mine electrification but applies to diesel powered equipment in purification and refining stages.

- **Parameter Value**: Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces diesel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity

- **Expected parameter name in parameter excels:** "electrification of equipment"
- **Applies to:**

  - Purification and refining stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"diesel\"

- **Modelling limitiations**:
  - The parameter is based on efficiencies of electric mining trucks and may not be representative for other electrification technologies.

Low T Heat Electrification
~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_low_t_heat_electrification()``

Electrifies thermal processes by replacing heat from fuel boilers or industrial heat sources with electric heating. Electric boilers and resistance furnaces are assumed to have 99% efficiency compared to 82% for fuel boilers (Schoeneberger et al., 2022; Frauenhofer ISI, 2024) (see :doc:`references`).
We assume here that thermal processes that can be fully electrified are boilers and auxiliar/start-up heat sources for furnaces. These are typically operated on light fuel oil or liquified petroleum gas. Natural gas can also be used in boilers.
Boilers can be electrified and pre-furnace heaters can be electrified using resistance furnaces (Frauenhofer ISI, 2024).

- **Parameter Value**: Fraction of thermal energy to be electrified (e.g., 0.5 for 50% electrification)
- **Effect**: Reduces heat/fuel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity based on efficiency conversions (99% for electric heating vs 82% for fuel boilers)

- **Expected parameter name in parameter excels:** "low T heat electrification"
- **Applies to:**

  - All stages (mining, concentration, purification, refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"light fuel oil\"
  - \"liquefied petroleum gas\"
  - \"at boiler\"

- **Modelling limitiations**:
  - The parameter is based on efficiencies of electric boilers and resistance furnaces and may not be representative for other electrification technologies.
  - The boiler or furnace itself is not modelled.
  - The electrification option is treated as a drop-in solution and does not require any redesign of the process to be electrified.


High T Heat Generation via Hydrogen
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_high_t_heat_generation_via_h2()``

Replaces high temperature heat from fossil sources with heat from hydrogen combustion. 
We assume that the hydrogen heat generation technology is a hydrogen-fired gas turbine as assumed in Terlouw et al. (2025) (see :doc:`references`).
The inventory is either taken from the background database if it is premise or added as a new inventory adapted from premise 2.3.7 (Sacchi et al., 2022), which is based on parameters provided by Ozawa et al. (2019) (see :doc:`references`).
The inventory can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`.
If the fossil fuel heat carrier is a direct exchange in weight in the activity, then the hydrogen equivalent is in weight is added as an exchange and direct emissions from fossil fuel combustion are reduced.
It is possible that natural gas is used as a reductant in some cases (e.g., anode furnace for copper smelting). In such cases we assume that hydrogen can be used as a drop-in solution as demonstrated by Aurubis with hydrogen ready furnaces from Metso (Aurubis, 2021) (see :doc:`references`).

- **Parameter Value**: Fraction of high T heat supplied by fossil energy carriers to be replaced by hydrogen (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces high T heat exchange by multiplying by (1 - parameter_value), and adds equivalent heat from hydrogen combustion.

- **Expected parameter name in parameter excels:** "high T heat generation via H2"
- **Applies to:**

  - All stages (mining, concentration, purification, refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**
    - \"heat, district or industrial\",
    - \"natural gas, high pressure\",
    - \"natural gas, low pressure\",
    - \"natural gas, liquefied\",
    - \"heavy fuel oil\",

- **Modelling limitiations**:
  - The inventory is based on gas turbine technology and may not be representative for other hydrogen heat generation technologies.
  - The heat generated may not be equivalent (can be higher or lower) to the heat from fossil fuel combustion that is needed for a specific process.
  - If natural gas is used as a reductant in a process, then hydrogen may not be a drop-in solution without further redesigned to use hydrogen as a reductant.

Tailings Bioleaching
~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_tailings_bioleaching()``

Applies bioleaching treatment to sulfidic tailings in mining and concentration stages as an alternative processing method. The inventory for bioleaching is based on data from Di Maria et al. (2024) and can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`. 
The multifunctionality of the co-products from the bioleaching process are handeled via economic allocation with an alternative dataset provided which handles subsitution as recommended by the ICMM (Berger, 2026) (see :doc:`references`).
The share of alternative tailings management routes (bioleaching and backfilling) can not be greater than 100%. Both parameters form the share group "sulfidic tailings": each share refers to the original tailings flow.

- **Parameter Value**: Fraction of tailings to be treated with bioleaching
- **Effect**: Reduces tailings exchange by multiplying by (1 - parameter_value), and adds equivalent of tailings treated with bioleaching.

- **Expected parameter name in parameter excels:** "tailings bioleaching"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"sulfidic tailings\"

- **Modelling limitiations**:
  - The inventory to model bioleaching is specific to one sulfidic tailings site and tailings composition (Di Maria et al., 2024) (see :doc:`references`) and may not be representative for other tailing compositions. This is also relevant as allocation of environmental impacts to co-products depends on the tailings composition and the resulting co-products quantity.
  - Allocation of environmental impacts to co-products is based on economic allocation with average historic market prices, which may no be representative for future market prices.
  - Co-products are assumed to be sold and not recirculated in a closed-loop.

Tailings Backfilling
~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_tailings_backfilling()``

Replaces tailings impoundment of sulfidic tailings with backfilling the tailings. The inventory for backfilling is based on Adrianto et al. (2023) (see :doc:`references`) and can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`. 
The share of alternative tailings management routes (bioleaching and backfilling) can not be greater than 100%. Both parameters form the share group "sulfidic tailings": each share refers to the original tailings flow.

- **Parameter Value**: Fraction of tailings to be managed with backfilling
- **Effect**: Reduces tailings exchange by multiplying by (1 - parameter_value), and adds equivalent of tailings managed by backfilling.

- **Expected parameter name in parameter excels:** "tailings backfilling"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"sulfidic tailings\"

- **Modelling limitiations**:
  - The inventory to model backfilling is specific to sulfidic copper tailings (Adrianto et al., 2023) (see :doc:`references`) and may not be representative for other tailings types.
  - The parameter does not consider local geological conditions, which may limit the feasibility of backfilling for specific mines, i.e., activity datasets (this is a modelling constraint but relates more to the assumption of how much tailings can be backfilled).

H2 Plasma Reduction FeNi
~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_h2_plasma_reduction_feni()``

Substitutes ferronickel (FeNi) produced via the rotary-kiln electric furnace (RKEF) route with FeNi produced via hydrogen-plasma smelting reduction (HPSR).
The parameter only applies to the RKEF route producing FeNi. It substitutes the purification and refining stage completely with the dataset "Purification and refining of ferronickel (FeNi) - hydrogen-plasma smelting reduction (HPSR)" (i.e., the processing steps of rotary dryer, rotary kiln and electric furnace), as HPSR is no drop-in solution but requires major changes in process design.
The inventory is based on Manzoor et al. (2025) (see :doc:`references`) and can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>` (including additional information on modelling choices).

- **Parameter Value**: Fraction of FeNi supplied via HPSR instead of RKEF (e.g., 0.5 for 50% substitution)
- **Effect**: Reduces the RKEF exchange by multiplying by (1 - parameter_value) and adds the equivalent amount of FeNi (1:1 in kg) from HPSR.

- **Expected parameter name in parameter excels:** "H2 plasma reduction FeNi"
- **Applies to:**

  - Activities whose name contains ("FeNi production" or "ferronickel production") and ("RKEF" or "rotary-kiln electric furnace")
  - Nickel

- **Exchanges modified (if exchange name contains):**

  - (\"FeNi\" or \"ferronickel\") and (\"RKEF\" or \"rotary-kiln electric furnace\") (technosphere)

- **Modelling limitiations**:
  - The inventory is based on small-scale operation calculations and data (Manzoor et al., 2025).
  - Manzoor et al. (2025) process 24.65 t of ore/concentrate with 1.56% Ni per t of FeNi. This might not be consistent with the Ni content of the ore processed in the dataset where HPSR replaces the RKEF route.
  - The HPSR dataset is global (GLO), while the replaced RKEF datasets are site specific.

Low Consumable Anode Use
~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_low_consumable_anode()``

Substitutes the conventional (prebaked/paste) carbon anode used in the electrolysis of the Hall-Heroult process for aluminium (Al) production with a low consumable NiFe2O4-NiO-Ni-Cu anode.
The inventory and the novel anode are taken from Paz et al. (2026) (see :doc:`references`) and can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`.
The dataset that replaces the conventional anode describes the usage of the low consumable anode, i.e., it is already scaled to the consumption rate of the low consumable anode of 0.0001 kg anode per kg of Al produced. It is therefore added per kg of Al electrolysed (the amount of the electrolysis exchange of the activity), not as a mass substitute of the carbon anode.
The usage of the novel anode also increases the electricity demand of the electrolysis by a factor of 1.214 (16 kWh vs. 13.18 kWh electricity used in the cell per kg of Al with the novel vs. the conventional anode). The handler follows the electrolysis exchange of the activity (name contains "electrolysis") to the electrolysis activity and scales its electricity exchange accordingly.
As the direct emissions from consuming the carbon anode are assumed to be reduced, the fossil CO2 emissions of the electrolysis are reduced in proportion to the share of Al produced with the low consumable anode.

- **Parameter Value**: Share of Al produced with the low consumable anode (e.g., 0.5 for 50%)
- **Effect**:

  - Reduces the conventional anode exchange by multiplying by (1 - parameter_value) and adds the low consumable anode usage with parameter_value x kg of Al electrolysed (or x the production amount of the activity, if no electrolysis exchange is found).
  - Multiplies the electricity exchange of the electrolysis activity by 1 + parameter_value x (16/13.18 - 1), i.e., up to +21.4%.
  - Multiplies the fossil CO2 emissions of the electrolysis activity by (1 - parameter_value).

- **Expected parameter name in parameter excels:** "Low consumable anode use"
- **Applies to:**

  - Activities whose name contains "Al ingot production"
  - Aluminium

- **Exchanges modified (if exchange name contains):**

  - \"Anode/Paste production\" (technosphere)
  - Electricity (high, medium, or low voltage) and \"Carbon dioxide, fossil\" in the linked electrolysis activity

- **Modelling limitiations**:
  - Other direct emissions tan carbon dioxide related to the carbon anode consumption are not changed, as it is unclear if the low consumable anode would reduce them as well.
  - Datasets where the anode is a direct input to the electrolysis activity are not covered yet.

Process Efficiency
^^^^^^^^^^^^^^^^^^

Energy Efficiency
~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_energy_efficiency_mc()`` / ``apply_energy_efficiency_pr()``

Exists separately for mining/concentration and purification/refining stages to allow for different energy efficiency assumptions for these stages.
Reduces energy use in technosphere exchanges through improved efficiency measures.
This refers to energy efficiency improvements from process integration, automation, management systems integration, heat recovery, technology upgrades e.g., high pressure grinding rolls vs ball mills, in-pit crushing and conveyer belt transportation, and other efficiency measures that can be applied to the existing processes without major changes of the underlying technology.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in energy use)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

-- **Expected parameter name in parameter excels:** "energy efficiency M/C" / "energy efficiency P/R"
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

- **Modelling limitiations**:
  - The parameter is assumed to affect all energy exchanges in the same way, although in reality some exchanges may be more affected than others.

# TODO: split this for stages

Material Efficiency
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_material_efficiency_mc()`` / ``apply_material_efficiency_pr()``

Exists separately for mining/concentration and purification/refining stages to allow for different material efficiency assumptions for these stages.
Reduces material use in technosphere exchanges through improved efficiency measures.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in material use)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

-- **Expected parameter name in parameter excels:** "material efficiency M/C" / "material efficiency P/R"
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

- **Modelling limitiations**:
  - The parameter is assumed to affect all material exchanges in the same way, although in reality some exchanges may be more affected than others.


Recovery Efficiency
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_recovery_efficiency_mc()`` / ``apply_recovery_efficiency_pr()``

Exists separately for mining/concentration and purification/refining stages to allow for different recovery efficiency assumptions for these stages.
Reduces all exchange amounts, as recovery efficiency increases, i.e., producing the same product amount with less exchanges.
Here we assume that recovery efficiency improvements also affect outputs to the biosphere and technosphere.
We also assume that recovery efficiency increases only apply to mining and concentration stages, as recovery efficiency improvements in purification and refining stages are usulally quite high already, leaving less room for improvement compared to mining and concentration stages (Nassar et al., 2022) (see :doc:`references`).

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% improvment of recovery efficiency)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

-- **Expected parameter name in parameter excels:** "recovery efficiency M/C" / "recovery efficiency P/R"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - all

- **Modelling limitiations**:
  - The parameter is assumed to affect all exchanges in the same way, although in reality some exchanges may be more affected than others.

Material Inputs
^^^^^^^^^^^^^^^

Water Circularity
~~~~~~~~~~~~~~~~~

**Handler:** ``apply_water_circularity()``

Reduces water use in biosphere and technosphere exchanges through improved water recycling and adds activity for slurry dewatering based on data from Adiansyah et al. (2017), which can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`.
Adding the inventory for slurry dewater treatment allows to capture the environmental impacts of the additional treatment steps to recirculate the water, like energy and material inputs.
We do not account for potentially increasing energy demand for pumps with for thickened slurry transportation Adiansyah et al. (2016) (see :doc:`references`). 
We also do not account for potentially reduced land use impacts from reduced tailings volumes.
We assume that other parameters regarding the tailings management (e.g., tailings bioleaching and backfilling) are not affected by the water circularity parameter.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in water use)
- **Effect**: Reduces water input amounts by multiplying by (1 - parameter_value) and adds equivalent amount of water treated in a slurry dewatering process (in cubic meter; tap water in kilogram is converted with a water density of 1000 kg/m3). Forms the share group "water supply" with water source: both shares refer to the original water flow and must sum to at most 1.

- **Expected parameter name in parameter excels:** "water circularity"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"water\" (biosphere, natural resource categories only: water withdrawal, not water emissions)
  - \"tap water\" (technosphere)

- **Modelling limitiations**:
  - The inventory for slurry dewatering is specific to coal mine tailings Adiansyah et al. (2017) (see :doc:`references`) and may not be representative for all tailings types.
  - The inventory for slurry dewatering is based on a specific treatment process and may not be representative for all treatment processes.
  - Other auxiliar processes for water recirculation (e.g., pumping of water, pumping of thickened slurry), as well as changed tailings storage are not accounted for
  - The relation between recoverd water and energy inputs is modelled linearly although in reality it is likely exponential Adiansyah et al. (2016) (see :doc:`references`).

Water Source
~~~~~~~~~~~~

**Handler:** ``apply_water_source()``

Reduces water use in biosphere and technosphere exchanges by substituting freshwater with desalinated seawater.
The dataset used to model desalinated seawater is based on the ecoinvent dataset "tap water production, seawater reverse osmosis, conventional pretreatment, baseline module, single stage".

- **Parameter Value**: Fractional subsitution (e.g., 0.2 for 20% subsitution of water source)
- **Effect**: Reduces water input amounts by multiplying by (1 - parameter_value) and adds equivalent amount of water from desalinated seawater (in kilogram; water withdrawal in cubic meter is converted with a water density of 1000 kg/m3). Forms the share group "water supply" with water circularity: both shares refer to the original water flow and must sum to at most 1.

- **Expected parameter name in parameter excels:** "water source"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"water\" (biosphere, natural resource categories only: water withdrawal, not water emissions)
  - \"tap water\" (technosphere)

- **Modelling limitiations**:
  - The inventory for desalinated seawater is based on a specific treatment process and may not be representative for all treatment processes (see other datasets in ecoinvent).
  - The inventory may not represent the transportation distance from the desalination plant to the mine site well, as this is highly site specific.

Biobased Reductant
~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_biobased_reductant()``

Substitutes a fraction of the reductant (either coal or coke) with a bio-based alternative in purification and refining processes.
Bio-based reductants can be a viable alternative to coal or coal derived reducants, but needs additional treatment to imporove properties to function as an alternative (Harvey et al., 2022). 
Different treatment options are available to tailor bio-based reductants to the specific requirements of the pyrometallurgical processes (Surup et al., 2023).
Here we use an inventory of a pelletized biocarbon reductant, produced to replace coke, from Gul et al. (2021) (see :doc:`references`), which can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>` (including some additional information on modelling choices).
We use the inventory not only to subsitiute coke but also coal, where it fucntions as a proxy inventory representing generic treatment steps that have to be applied to bio-based reductants to make them suitable for use in pyrometallurgical processes.
If the reductant is modelled as an energy exchange in th original activity, then it is read as a heat production only and not as a reductant. Heat production is handeled by the "high T heat generation via H2" parameters.

The emission factor of 3.5839 kgCO2/kg used here represents the CO2 taken up during biomass growth for the pelletized biocarbon reductant, manually calculated for the underlying inventory (Gul et al., 2021). The handler multiplies this factor by the amount of biocarbon added to estimate the biogenic CO2 uptake, and converts it into a CO-equivalent using stoichiometric molar mass ratios (44, 28, and 12 kg/kmol for CO2, CO, and C respectively). Both the CO2 uptake and its CO-equivalent are compared against the fossil CO2 and CO already reported in the activity's biosphere exchanges, and only the remaining shortfall - if any - is added to the activity's fossil CO2 biosphere exchange.

- **Parameter Value**: Fraction of reductant to substitute (e.g., 0.3 for 30% substitution of coke/coal)
- **Effect**: Reduces coke/coal exchange by multiplying by (1 - parameter_value), adds equivalent bio-based reductant, and corrects the activity's fossil CO2 biosphere exchange for any shortfall between the calculated biogenic CO2 uptake and the emissions already reported in the dataset.

- **Expected parameter name in parameter excels:** "biobased reductant"
- **Applies to:**

  - Purification and refining stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"coke\"
  - \"coal\"

- **Exchanges excluded (if exchange name contains):**

  - \"coal gas\" (e.g., coal gas used in the Magnesium Pidgeon process is not a solid reductant and should not be substituted)

- **Modelling limitiations**:
  - The inventory from Gul et al. (2021) (see :doc:`references`) is used as a proxy for generic bio-based reductants. The inventory is specific to application in the steel industry.
  - The inventory is based on a specific feedstock (wood) and specific production process (pyrolysis). Other feedstocks and production processes may have different environmental impacts.

Hydrogen Reductant
~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_hydrogen_reductant()``

Substitutes a fraction of the reductant (either coal or coke) with hydrogen in purification and refining processes.
This parameter does not apply to any reductant (as the "biobased reducant" parameter does), because most reducing processes rely on solid reducing agents and need adjustment for hydrogen (Sommerfeld and Friedrich, 2021). 
Using hydrogen as a reductant can require significant changes to the processes (Dorning et al., 2024) and can subsitute multiple process steps (Roy et al., 2026) (see :doc:`references`).

- **Parameter Value**: Fraction of reductant to substitute (e.g., 0.3 for 30% substitution of coke/coal)
- **Effect**: 

- **Expected parameter name in parameter excels:** "hydrogen reductant"
- **Applies to:**

  - Purification and refining stages
  - 

- **Exchanges modified (if exchange name contains):**

  - \"coke\"
  - \"coal\"

# TODO: to be added to handlers for RM specifc routes



Energy Inputs
^^^^^^^^^^^^^

On-Site Renewable Electricity
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_on_site_renewable_electricity()``

Reduces grid electricity consumption by replacing it with on-site renewable electricity generation.
Inventories for renewable generation and battery storage are based on Istrate et al. (2024) (see :doc:`references`) and can be found in :download:`additional_inventories.xlsx <../../data/additional_inventories.xlsx>`.

- **Parameter Value**: Fraction of grid electricity to be replaced by on-site renewables (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces grid electricity exchange by multiplying by (1 - parameter_value), and adds renewable generation and battery storage

- **Expected parameter name in parameter excels:** "on-site renewable electricity"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"electricity\"

- **Modelling limitiations**:
  - Renewable energy system on-site is a generic system with a wind/solar split of 0.64/0.36 based on average optimal system design from Tong et al. (2021) (see :doc:`references`). This does not consider regional differences in renewable energy potential.
  - The sizing of the renewable energy system is not scaled to site specific absolute electricity demand but is based on an average scaling used by Istrate et al. (2023) (see :doc:`references`).
