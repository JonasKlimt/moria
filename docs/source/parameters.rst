Parameters
==========

Each parameter changes specific exchanges of mining, concentration, purification or refining activities. Scenario values are set in the :doc:`parameter-excel`. Which activities and exchanges a parameter targets is defined in :repo:`parameter_mapping.yml <moria/config/parameter_mapping.yml>`; the constants used in the calculations are in :repo:`model_variables.yml <moria/config/model_variables.yml>`.

Each entry below gives the parameter name to use in the workbook, the activities and exchanges it targets and its assumptions. Sources are listed in :doc:`references`. To add a parameter, see :doc:`add-parameter`.

Available Parameters
--------------------

Ore Grade
^^^^^^^^^

Based on energy to ore grade relations from literature, the energy for a default ore grade value and a scenario ore grade value is calculated. 
This allows to calculate the relative change in energy requirement for the scenario. The relative change is then applied to scale the exchanges of the activities.
Eventhouhg the ore grade relation are based on energy, the scaling is applied to all energy and material exchanges in the activities (and their emissions) as ore grade effects material use as well (Magdalena et al., 2021).
This assumes that the relative change in energy demand due to ore grade decline can be used as a proxy for the relative change in the energy and material inputs of the activities, which is a common approach in LCA studies to model ore grade decline (e.g., Harpprecht et al., 2021; Manjong et al., 2021; Van der Voet et al., 2019) (see :doc:`references`).

Flows that scale with the amount of ore handled rather than with the energy per kg of ore are scaled with the generic relation a = 1 and b = -1 instead
(default ore grade / scenario ore grade, ``ORE_GRADE_GENERIC_RELATION``). They are listed in ``moria/config/ore_grade_flows.yml``:

- **Technosphere**: names containing tailings, overburden, slag, sludge, landfill, waste, residue, used fluorescent lamp or used Li-ion battery (names containing wastewater are excluded; water is treated as a material).
- **Biosphere**: land transformation and occupation (``natural resource::land``).

In-ground resource extraction (``natural resource::in ground``, except water flows) is not affected by the ore grade and keeps its original amount.

**Assumption:** By-product metals (e.g., silver in a copper mine) are not affected by the ore grade change of the host metal. They are listed under the ``names_excluded`` of the biosphere block of the parameter in ``parameter_mapping.yml`` and keep their original amount.

Infrastructure, transport, water and all emissions keep the commodity-specific energy relation. The split is made inside the ore grade handlers, so one parameter (one Excel row) drives all relations.

Commodities without a specific relation are covered by the generic parameter "ore grade other" (see below).

- **Modelling limitiations**:
  - Energy ore grade relations are based on a limited number of case studies and may not be representative for all mining and concentration activities.
  - The energy relation is used as a proxy for the change of all remaining exchanges (e.g., infrastructure, transport, emissions), while not all of them might be affected in the same way by ore grade decline.
  - The classification of flows is name-based and derived from the Lai et al. (2025) inventories of Cu, Ni, Li, Pb, Zn, Au and Mn; other databases may need additions to ``ore_grade_flows.yml``.

Ore Grade Copper
~~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade()`` (registered as ``"ore grade copper"``)

Adjusts all exchanges in copper mining and concentration activities based on the ore grade-energy relationship taken from 
Van der Voet et al. (2019), who base their analysis on Northey et al. (2014) (see :doc:`references`).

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
Van der Voet et al. (2019), who base their analysis on Norgate and Jahanshahi (2006) (see :doc:`references`).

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
Van der Voet et al. (2019), who base their analysis on Norgate and Jahanshahi (2006) (see :doc:`references`).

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
Van der Voet et al. (2019), who base their analysis on Valero and Valero (2014) (see :doc:`references`).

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

Adjusts all exchanges in gold mining and concentration activities based on the ore grade-energy relationship taken from 
Calvo et al. (2016) (see :doc:`references`).

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts using the relative change in energy demand, calculated from the ore grade-energy function, between the default and scenario ore grade values.

- **Expected parameter name in parameter excels:** "ore grade gold"
- **Applies to:**

  - Gold
  - Mining and concentration stages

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

Ore Grade Other
~~~~~~~~~~~~~~~

**Handler:** ``_apply_ore_grade_other()`` (registered as ``"ore grade other"``)

Generic ore grade parameter for commodities without a commodity-specific ore grade-energy relation. Every
exchange of the mining and concentration activities of the commodities listed in the ``materials`` entry of
``parameter_mapping.yml`` (currently aluminium and PGM) is scaled with a = 1 and b = -1
(``ORE_GRADE_GENERIC_RELATION`` in ``model_variables.yml``), i.e., with the default ore grade divided by the scenario ore grade.
To cover another commodity, add its material key (from ``mineral_dataset_naming_convention.yml``) to that list, or
give it a specific ``ore grade <commodity>`` parameter with its own energy relation.

- **Parameter Value**: Scenario ore grade value and default ore grade value.
- **Effect**: Scales all exchange amounts with default ore grade / scenario ore grade.
- **Expected parameter name in parameter excels:** "ore grade other"
- **Applies to:**

  - Aluminium and PGM (extendable, see above)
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
If the dataset modelled the mining trucks as "diesel burned in building machines" then a proxy inventory is added for "electricity, used in buildinge machine" (to be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`) based on data from Balboa-Espinoza et al. (2023) and Dai et al. (2018) (see :doc:`references`).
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
  - The efficiencies of haul trucks might not apply to other diesel powered equipment at site (e.g., excavators). 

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
If the fuel is a direct exchange in weight (kg), the direct combustion emissions (CO2, CH4, N2O; IPCC, 2006) of the fuel that is no longer burned are subtracted from the matching biosphere exchanges. This is based on the absolute fuel reduction, independent of the boiler and electric heating efficiencies.

- **Parameter Value**: Fraction of thermal energy to be electrified (e.g., 0.5 for 50% electrification)
- **Effect**: Reduces heat/fuel exchange by multiplying by (1 - parameter_value), and adds equivalent electricity based on efficiency conversions (99% for electric heating vs 82% for fuel boilers)

- **Expected parameter name in parameter excels:** "low T heat electrification"
- **Applies to:**

  - Concentration, purification and refining stages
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
The inventory can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`.
If the fossil fuel heat carrier is a direct exchange in weight in the activity, then the hydrogen equivalent is in weight is added as an exchange and direct emissions from fossil fuel combustion are reduced.
It is possible that natural gas is used as a reductant in some cases (e.g., anode furnace for copper smelting). In such cases we assume that hydrogen can be used as a drop-in solution as demonstrated by Aurubis with hydrogen ready furnaces from Metso (Aurubis, 2021) (see :doc:`references`).
Heat from coal (e.g., "heat production, at hard coal industrial furnace 1-10MW") and direct inputs of hard coal or lignite are also replaced, because in most activities coal is used for heat generation and not as a reductant.
This does not apply to ferro metal/alloy, steel and RKEF activities, where coal is a reductant and is substituted by the "biobased reductant" parameter instead (see the table below).
Coke is never replaced by this parameter, because it is a reductant (handled by "biobased reductant").
Heat and power co-generation (natural gas, oil, hard coal, lignite) is replaced as a whole, so only its heat share is meant to be substituted by hydrogen heat.
If co-generation is substituted by hydrogen heat, the power part of the co-generation has to be addressed with the "on-site renewable electricity" parameter (see `On-Site Renewable Electricity`_).

.. list-table:: Allocation of fossil heat carriers between "high T heat generation via H2" and "biobased reductant"
   :header-rows: 1

   * - Exchange
     - Other activities
     - Ferro/RKEF activities
   * - Natural gas, heavy fuel oil, natural gas/oil heat
     - H2
     - H2
   * - Coal heat, hard coal, lignite, coal co-generation
     - H2
     - biobased reductant
   * - Coke heat, direct coke
     - biobased reductant
     - biobased reductant

Ferro/RKEF activities are activities whose name contains \"ferro\", \"silico\", \"steel\", \"fe \", \"iron\", \"rkef\" or \"rotary-kiln electric furnace\".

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
  - \"heat production, natural gas\",
  - \"heat and power co-generation, natural gas\",
  - \"heat and power co-generation, oil\",
  - In activities that are not ferro/RKEF activities (see above): \"hard coal\" (this also captures hard coal briquettes and hard coal co-generation) and \"lignite\".
  - Exchanges containing \"steam\" are excluded; they are handled by "steam via heat pump".
  - Exchanges containing \"coke\" or \"coal\" are excluded from the first group; coke and coal in ferro/RKEF activities are handled by "biobased reductant". For the coal group, exchanges containing \"ash\", \"coke\" or \"gas\" (e.g., coal gas) are excluded.

- **Modelling limitiations**:
  - Co-generation datasets are replaced as a whole by hydrogen heat; the electricity they produce is not replaced and has to be handled by "on-site renewable electricity".
  - The inventory is based on gas turbine technology and may not be representative for other hydrogen heat generation technologies.
  - The heat generated may not be equivalent (can be higher or lower) to the heat from fossil fuel combustion that is needed for a specific process.
  - If natural gas is used as a reductant in a process, then hydrogen may not be a drop-in solution without further redesigned to use hydrogen as a reductant.

Steam via Heat Pump
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_steam_via_heat_pump()``

Replaces conventional steam with steam generated by an electric high temperature heat pump (HTHP) combined with a flash tank.
The inventory is taken from Zeilerbauer et al. (2023) (Table 6, 5 bar case) and can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>` (see :doc:`references`).
Two datasets are provided, so that the unit of the replaced exchange is kept: "steam production, via high temperature heat pump" (per kg of steam) and "heat from steam production, via high temperature heat pump" (per MJ of heat in steam).
The heat pump itself is part of the inventory ("high temperature heat pump production, for steam production").
Steam and heat are replaced one to one in mass (kg) or energy (MJ); the higher efficiency of the heat pump (COP of 1.87 for the 5 bar case) is part of the inventory (electricity demand per kg or MJ).

- **Parameter Value**: Share of steam that is replaced by steam from the heat pump (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces the steam exchange by multiplying by (1 - parameter_value) and adds the replaced amount from the heat pump dataset:

  - Exchange in kilogram: dataset "steam production, via high temperature heat pump".
  - Exchange in megajoule: dataset "heat from steam production, via high temperature heat pump".
  - Exchange in kilowatt hour: converted to megajoule (3.6 MJ/kWh) and added as "heat from steam production, via high temperature heat pump".
  - Exchanges in any other unit are left unchanged.

- **Expected parameter name in parameter excels:** "steam via heat pump"
- **Applies to:**

  - All stages (mining, concentration, purification, refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**
    - \"steam\",

- **Interaction with other parameters:** Parameters are applied in the order of ``parameter_mapping.yml``. "High T heat generation via H2" excludes exchanges containing "steam". The energy efficiency parameters (matching "steam" and "heat") also reduce the added heat pump exchanges.

- **Modelling limitiations**:
  - The inventory assumes steam of 5 bar. This may not be equivalent to the pressure of the steam that is replaced. Substituted steam datasets usually rely on the ecoinvent process "steam production, as energy carrier, in chemical industry".
  - The electric system is more energy efficient than conventional steam generation (COP of 1.87 for the 5 bar case). The substitution is therefore dominated by the electricity supply of the activity.
  - Substitution likely increases water consumption. The only water input to "steam production, as energy carrier, in chemical industry" (RER, ecoinvent 3.12 cut-off) is tap water, and its comment suggests a higher water input (kg) per MJ heat than the exchange value reports. The comment value is close to the water consumption reported by Zeilerbauer et al. (2023) (0.463 kg per MJ heat in steam), so the difference is partly an underestimation in the ecoinvent dataset.
  - Water losses are not declared in Zeilerbauer et al. (2023); the inventory per kg of steam assumes that all input water leaves as steam.

Tailings Bioleaching
~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_tailings_bioleaching()``

Applies bioleaching treatment to sulfidic tailings in mining and concentration stages as an alternative processing method. The inventory for bioleaching is based on data from Di Maria et al. (2024) and can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`. 
The multifunctionality of the co-products from the bioleaching process is resolved either via economic allocation (default) or via substitution as recommended by the ICMM (Berger, 2026) (see :doc:`references`). The dataset is chosen with the argument ``multifunctionality`` of ``parametrize_inventories`` (see :doc:`how-to-use`). So far, moria can only be run with these two options, and the choice only affects this bioleaching activity.
The share of alternative tailings management routes (bioleaching and backfilling) can not be greater than 100%. Both parameters form the share group "sulfidic tailings": each share refers to the original tailings flow.

*Economic allocation.* The environmental burdens of the process are multiplied by the revenue share of the tailings treatment (about 8.7%). Revenues are quantity times price from Di Maria et al. (2024): payable metal for Cu, Zn, Co and Ni, the produced mass for sand and gravel, and the avoided tailings for the treatment itself. The numbers are listed on the "description" worksheet.

*Substitution.* Sand and gravel are always credited with ecoinvent datasets. The metal co-products are credited with datasets of the **foreground** database, so that the credits are parametrized together with the rest of the supply chain. For each metal, the dataset of the most important concentrate (for Co: intermediate and ore) supplier to the market is chosen, from the inventories of Lai et al. (2025):

.. list-table::
   :header-rows: 1

   * - Foreground dataset (reference product, location)
     - kg of dataset per kg payable metal
     - kg per kg tailings
     - ecoinvent substitute
   * - [M+C] Zinc (Zn) ore mining and concentration (for Smelting) (Zn concentrate, CN)
     - 0.54375 (Zn smelting route in China; the dataset is shared with Pb)
     - -0.00365
     - zinc mine operation
   * - [M+C] Copper (Cu) ore mining and concentration (China) (Cu concentrate, CN)
     - 6.4636 (pyrometallurgical Cu cathode route in China)
     - -0.0129
     - copper mine operation and beneficiation, sulfide ore
   * - [M+C] Nickel (Ni) ore mining and concentration (for NPI) (Ni concentrate, ID)
     - 10 (10% Ni, as 1 kg of the dataset is scaled to 1 kg NPI)
     - -0.0359
     - market for nickel concentrate, 16% Ni
   * - [C+P] Cobalt hydroxide (Co(OH)2) production - Hydrometallurgy (Co(OH)2, CD)
     - 2.8569 (Co metal route in DRC)
     - -0.0175
     - cobalt production
   * - [M] Copper (Cu) ore mining (Cobalt production) (Cu ore, CD)
     - 290.911 (Co metal route in DRC, share allocated to Co)
     - -1.78
     - cobalt production

The amounts are the payable metal (Di Maria et al., 2024), multiplied by the amount of the dataset that the foreground route itself consumes per kg of that metal, and divided by the 167,900 t of tailings treated.

- A foreground dataset is only used if name, reference product, location and unit (kilogram) match exactly.
- The choice is made for the five datasets together: if any of them is missing in the foreground, moria uses the dataset "bioleaching (substitution w/ ecoinvent activities)", which credits all four metals with the ecoinvent substitutes listed above (ecoinvent grades: 59% Zn, 29.63% Cu, 16% Ni concentrate and cobalt metal). The missing datasets are printed.
- The ecoinvent substitutes are **not parametrized**, unless moria is run on ecoinvent itself (the database passed as ``fg_db``).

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
  - Allocation of environmental impacts to co-products is based on economic allocation with the prices reported by Di Maria et al. (2024), which may not be representative for future market prices.
  - Co-products are assumed to be sold and not recirculated in a closed-loop.
  - With substitution, the amounts follow one foreground route per metal; other routes consume different amounts. They are constants copied from the inventories and do not follow later changes to them.
  - The cobalt hydroxide and ore amounts carry the Cu/Co allocation of the inventories.
  - A foreground dataset used as a credit can also send its tailings to bioleaching, which creates a loop between the two activities.

Tailings Backfilling
~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_tailings_backfilling()``

Replaces tailings impoundment of sulfidic tailings with backfilling the tailings. The inventory for backfilling is based on Adrianto et al. (2023) (see :doc:`references`) and can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`. 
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
The inventory is based on Manzoor et al. (2025) (see :doc:`references`) and can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>` (including additional information on modelling choices).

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
The inventory and the novel anode are taken from Paz et al. (2026) (see :doc:`references`) and can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`.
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
Activities that belong to both stage groups (e.g. ``[M+C+P+R]``) only receive the purification/refining (P/R) parameter, never the mining/concentration (M/C) one.
Reduces energy use in technosphere exchanges through improved efficiency measures.
This refers to energy efficiency improvements from process integration, automation, management systems integration, heat recovery, technology upgrades e.g., high pressure grinding rolls vs ball mills, in-pit crushing and conveyer belt transportation, and other efficiency measures that can be applied to the existing processes without major changes of the underlying technology.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in energy use)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

-- **Expected parameter name in parameter excels:** "energy efficiency M/C" / "energy efficiency P/R"
- **Applies to:**

  - All stages (split by mining and concentration, purification and refining)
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
  - The parameter does not reduce direct emissions, as these are not attributable to the energy carriers alone but also stem from chemical reactions of the process.
  - The parameter is assumed to affect all energy exchanges in the same way, although in reality some exchanges may be more affected than others.
  - The parameter does not consider trade-offs between energy, material and recovery efficiencies.

Material Efficiency
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_material_efficiency_mc()`` / ``apply_material_efficiency_pr()``

Exists separately for mining/concentration and purification/refining stages to allow for different material efficiency assumptions for these stages.
Activities that belong to both stage groups (e.g. ``[M+C+P+R]``) only receive the purification/refining (P/R) parameter, never the mining/concentration (M/C) one.
Reduces material use in technosphere exchanges through improved efficiency measures.

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% reduction in material use)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

-- **Expected parameter name in parameter excels:** "material efficiency M/C" / "material efficiency P/R"
- **Applies to:**

  - All stages (split by mining and concentration, purification and refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"lime\"
  - \"magnesium\"
  - \"sulfur\"
  - \"acid\"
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
  - \"coal\" and \"coke\" (only for the purification/refining parameter)

- **Modelling limitiations**:
  - The parameter does not reduce direct emissions, as these are not attributable to the materials alone but also stem from chemical reactions of the process.
  - The parameter is assumed to affect all material exchanges in the same way, although in reality some exchanges may be more affected than others.
  - The parameter does not consider trade-offs between energy, material and recovery efficiencies.


Recovery Efficiency
~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_recovery_efficiency_mc()`` / ``apply_recovery_efficiency_pr()``

Exists separately for mining/concentration and purification/refining stages to allow for different recovery efficiency assumptions for these stages.
Activities that belong to both stage groups (e.g. ``[M+C+P+R]``) only receive the purification/refining (P/R) parameter, never the mining/concentration (M/C) one.
Reduces all exchange amounts, as recovery efficiency increases, i.e., producing the same product amount with less exchanges.
Here we assume that recovery efficiency improvements also affect outputs to the biosphere and technosphere.
Recovery efficiency improvements in purification and refining stages are usually quite high already, leaving less room for improvement compared to mining and concentration stages, so lower P/R values are expected (Nassar et al., 2022) (see :doc:`references`).

- **Parameter Value**: Fractional reduction (e.g., 0.2 for 20% improvment of recovery efficiency)
- **Effect**: Multiplies exchange amount by (1 - parameter_value)

-- **Expected parameter name in parameter excels:** "recovery efficiency M/C" / "recovery efficiency P/R"
- **Applies to:**

  - All stages (split by mining and concentration, purification and refining)
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - all

- **Modelling limitiations**:
  - The parameter is assumed to affect all exchanges in the same way, although in reality some exchanges may be more affected than others.
  - The parameter does not consider trade-offs between energy, material and recovery efficiencies.

Material Inputs
^^^^^^^^^^^^^^^

Water Circularity
~~~~~~~~~~~~~~~~~

**Handler:** ``apply_water_circularity()``

Reduces water use in biosphere and technosphere exchanges through improved water recycling and adds activity for slurry dewatering based on data from Adiansyah et al. (2017), which can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`.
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
Coke is substituted in all purification and refining activities, except anode production, electrolysis, synthetic graphite and sintering, where coke is not a reductant.
Coal is substituted only in ferro metal/alloy, steel and RKEF activities (name contains \"ferro\", \"silico\", \"steel\", \"fe \", \"iron\", \"rkef\" or \"rotary-kiln electric furnace\"), where it is a reductant. These activities also substitute coke.
In all other activities coal is used for heat generation and is replaced by "high T heat generation via H2" (see the table in that section).
Bio-based reductants can be a viable alternative to coal or coal derived reducants, but needs additional treatment to imporove properties to function as an alternative (Harvey et al., 2022). 
Different treatment options are available to tailor bio-based reductants to the specific requirements of the pyrometallurgical processes (Surup et al., 2023).
Here we use an inventory of a pelletized biocarbon reductant, produced to replace coke, from Gul et al. (2021) (see :doc:`references`), which can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>` (including some additional information on modelling choices).
We use the inventory not only to subsitiute coke but also coal, where it fucntions as a proxy inventory representing generic treatment steps that have to be applied to bio-based reductants to make them suitable for use in pyrometallurgical processes.
Heat from coal or coke is also substituted. If the exchange is in megajoule and "heat" is in its name, the handler copies the dataset that supplies this heat (e.g., "heat production, at hard coal industrial furnace 1-10MW"). This assumes that coke/coal heat exchanges are subistuted by the same furnace technology, but burning biocarbon (coke grade) instead of coke/coal.
In the copy, all coke and coal inputs (in kilogram or megajoule) are substituted by the same mass of pelletized biocarbon, applying the same logic as for a direct reductant exchange at 100%.
The copy is added to the database once and reused by all exchanges that need it. In the copy's name and reference product, "hard coal coke", "coal coke" and "hard coal" are replaced by "bio-based coke" (e.g., "heat production, at bio-based coke industrial furnace 1-10MW"). If none of these terms is in the name, ", bio-based coke" is appended.
The original heat exchange is multiplied by (1 - parameter_value) and an exchange to the copy with the remaining share is added.
Heat from coke, and heat from coal in ferro/RKEF activities, is therefore excluded from the "high T heat generation via H2" parameter. In superstructure mode, the copies are part of the base database.

- **Parameter Value**: Fraction of reductant to substitute (e.g., 0.3 for 30% substitution of coke/coal)
- **Effect**: Reduces coke/coal exchange by multiplying by (1 - parameter_value), and adds the equivalent bio-based reductant.

- **Expected parameter name in parameter excels:** "biobased reductant"
- **Applies to:**

  - Purification and refining stages
  - All raw materials/minerals/metals
  - Coke: all activities except those containing \"anode\", \"electrolysis\", \"synthetic graphite\" or \"sintering\"
  - Coal: ferro/RKEF activities only

- **Exchanges modified (if exchange name contains):**

  - \"coke\" (all applicable activities)
  - \"coal\" (ferro/RKEF activities only)

- **Exchanges excluded (if exchange name contains):**

  - \"ash\", \"gas\", \"co-generation\", \"ferromanganese\" for coke
  - \"coke\", \"coal gas\" (e.g., coal gas used in the Magnesium Pidgeon process is not a solid reductant and should not be substituted), \"coal ash\", \"co-generation\", \"ferromanganese\" for coal (set in ``parameter_mapping.yml``)
  - Inside the copied heat datasets, inputs containing \"coal gas\" or \"heat\" are not substituted.

- **Modelling limitiations**:
  - The inventory from Gul et al. (2021) (see :doc:`references`) is used as a proxy for generic bio-based reductants. The inventory is specific to application in the steel industry.
  - Heat is only substituted if the activity links directly to a dataset with coke or coal inputs. Heat markets (e.g., "market for heat, district or industrial, other than natural gas") are not followed: they do not contain heat from coal or coke at industrial furnaces, so the parameter does not apply to them. Markets without "coal" or "coke" in their name are not matched by this parameter and are treated as any other heat market by "high T heat generation via H2". If a directly linked dataset whose name contains "coal" or "coke" has no coke or coal input, a warning is printed and the exchange is left unchanged.
  - Other heat exchanges of the copied dataset (e.g., infrastructure) are kept unchanged, and the heat is assumed to be generated by the same furnace technology when burning biocarbon.
  - The inventory is based on a specific feedstock (wood) and specific production process (pyrolysis). Other feedstocks and production processes may have different environmental impacts.
  - Combustion emissions stay in the bio-based heat copy. It keeps, for example, 0.000625 kg SO\ :sub:`2` per MJ, as if the biocarbon contained the sulphur of coal.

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

- **Modelling limitiations**:
  - The parameter only applies to FeNi production from RKEF route


Energy Inputs
^^^^^^^^^^^^^

On-Site Renewable Electricity
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Handler:** ``apply_on_site_renewable_electricity()``

Reduces grid electricity consumption by replacing it with on-site renewable electricity generation.
Inventories for renewable generation and battery storage are based on Istrate et al. (2024) (see :doc:`references`) and can be found in :repo:`additional_inventories.xlsx <moria/data/additional_inventories.xlsx>`.

- **Parameter Value**: Fraction of grid electricity to be replaced by on-site renewables (e.g., 0.3 for 30% replacement)
- **Effect**: Reduces grid electricity exchange by multiplying by (1 - parameter_value), and adds renewable generation and battery storage

- **Expected parameter name in parameter excels:** "on-site renewable electricity"
- **Applies to:**

  - Mining and concentration stages
  - All raw materials/minerals/metals

- **Exchanges modified (if exchange name contains):**

  - \"electricity\" (exchanges containing \"transport\" are excluded, e.g., freight train, electricity)

- **Modelling limitiations**:
  - Renewable energy system on-site is a generic system with a wind/solar split of 0.64/0.36 based on average optimal system design from Tong et al. (2021) (see :doc:`references`). This does not consider regional differences in renewable energy potential.
  - The sizing of the renewable energy system is not scaled to site specific absolute electricity demand but is based on an average scaling used by Istrate et al. (2023) (see :doc:`references`).
