Model structure
===============

A short overview for developers. To add a parameter, follow :doc:`add-parameter`. Function-level documentation is in the :doc:`api`.

Pipeline
--------

``parametrize_inventories()`` in :repo:`main.py <simpl_minerals/main.py>` is the only public entry point. It runs an extract, transform, load pipeline on **wurst format** (a list of activity dicts, each with an ``exchanges`` list). Brightway input is converted to wurst on the way in and written back on the way out; wurst input passes straight through.

.. list-table::
   :header-rows: 1
   :widths: 14 36 50

   * - Stage
     - File
     - Does
   * - extract
     - ``extract/extract_db.py``
     - Detects Brightway or wurst input, converts to wurst, prints how many activity names match the naming convention
   * -
     - ``extract/extract_parameters.py``
     - Reads the ``parameters`` sheet of the workbook to ``{scenario: {parameter: [entries]}}`` and validates it
   * -
     - ``extract/extract_additional_lcis.py``
     - Imports the extra inventories needed by the active parameters from ``data/additional_inventories.xlsx`` and links them to the background
   * - transform
     - ``transform/parametrization.py``
     - Finds the activities and exchanges each parameter targets and calls its handler
   * -
     - ``transform/handlers.py``
     - One handler function per parameter; changes an exchange in place
   * - load
     - ``load/export_db.py``
     - Writes a Brightway database (an existing one of that name is overwritten) or returns the wurst list
   * -
     - ``load/export_scenario_difference.py``
     - Superstructure mode: builds and writes the scenario difference file

Data format
-----------

.. code-block:: python

   activity = {
       "name": str, "reference product": str, "location": str, "unit": str,
       "database": str, "code": str,
       "exchanges": [exchange, ...],
   }
   exchange = {
       "name": str, "amount": float, "unit": str,
       "type": "production" | "technosphere" | "biosphere",
       "input": (database, code),
       "comment": str,        # appended by the model when it modifies the exchange
   }

Invocation modes
----------------

``_resolve_mode()`` in ``main.py`` selects the mode from the argument combination:

- ``mode_1_brightway_excel``: Brightway ``fg_db`` name, ``excel_filepath``, ``bg_db``. One database per scenario.
- ``mode_2_wurst_excel``: wurst ``fg_db`` and ``excel_filepath``; the list is also the background. One scenario.
- ``mode_4_brightway_superstructure``: mode 1 inputs and ``superstructure=True``. One base database with all additional inventories plus a scenario difference file.
- ``mode_3_wurst_iam``: wurst ``fg_db`` and ``iam_data`` (premise input). Not yet documented for users.

For multi-scenario Brightway runs, each scenario re-extracts the source database instead of copying it.

How activities and parameters are matched
-----------------------------------------

For each parameter, ``apply_parameters()`` walks :repo:`parameter_mapping.yml <simpl_minerals/config/parameter_mapping.yml>` and

1. selects candidate activities by material and stage (aliases from the naming convention file), activity name selectors and location,
2. selects candidate exchanges by type and name selectors within these activities,
3. calls the handler registered under the parameter name for every matched exchange and appends a comment with the change to it.

The rows of a parameter in the workbook are applied from the most to the least specific scope (``parameter_scope_utils.py``, ``_plan_scopes`` in ``parametrization.py``). Parameters apply in the order of the mapping file, so exchanges added by one parameter can be modified by later ones. Parameters of one ``share_group`` split the same original flow.

Helper functions
----------------

Handlers stay short and call generic helpers in ``utils/``:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Module
     - Contents
   * - ``db_modification_utils.py``
     - Scale exchanges, find providers, add exchanges sourced from the background or the additional inventories
   * - ``energy_conversion_utils.py``
     - Energy carrier inference and unit conversion
   * - ``direct_emissions_utils.py``
     - Scale combustion emissions with fuel changes
   * - ``ore_grade_utils.py``
     - Ore-grade scaling of exchange amounts
   * - ``other_unit_conversion_utils.py``, ``mol_conversion_utils.py``
     - Unit conversion via density and molar mass
   * - ``parameter_scope_utils.py``, ``parameter_value_utils.py``
     - Activity/location scope of a workbook row; effective value (scenario minus default)
   * - ``load_utils.py``, ``profiling_utils.py``
     - YAML loading; optional timing output (``LCI_MODEL_PROFILE=1``)

Data storage
------------

.. list-table::
   :header-rows: 1
   :widths: 44 36 20

   * - File
     - Content
     - Read by
   * - :repo:`config/parameter_mapping.yml <simpl_minerals/config/parameter_mapping.yml>`
     - Which activities and exchanges each parameter targets
     - ``parametrization.py``
   * - :repo:`config/mineral_dataset_naming_convention.yml <simpl_minerals/config/mineral_dataset_naming_convention.yml>`
     - Stage and material aliases (:doc:`inventories`)
     - ``extract_db.py``, ``parametrization.py``
   * - :repo:`config/model_variables.yml <simpl_minerals/config/model_variables.yml>`
     - Baseline constants, read with ``model_var()``
     - ``handlers.py``
   * - :repo:`config/ore_grade_flows.yml <simpl_minerals/config/ore_grade_flows.yml>`
     - Flows scaled with the generic ore-grade relation
     - ore-grade handlers
   * - :repo:`config/iam_variable_mapping.yml <simpl_minerals/config/iam_variable_mapping.yml>`
     - IAM variables to parameters (premise input, not yet documented for users)
     - ``extract_iam_parameters.py``
   * - :repo:`data/additional_inventories.xlsx <simpl_minerals/data/additional_inventories.xlsx>`
     - Extra inventories, one worksheet per parameter
     - ``extract_additional_lcis.py``
   * - Parameter workbook (:doc:`parameter-excel`)
     - User assumptions
     - ``extract_parameters.py``

Tests
-----

``tests/conftest.py`` points ``BRIGHTWAY2_DIR`` to a temporary directory and builds a throwaway project from ``tests/data/background.yml`` (stub background and biosphere) and ``tests/data/fg_test.xlsx`` (synthetic foreground), so the suite runs without ecoinvent. ``tests/expected_changes.py`` lists every exchange each parameter must change; ``test_parameters_isolated.py`` asserts that exactly these change. ``test_config_consistency.py`` fails when mapping, handlers, worksheets and test scenarios disagree.

.. code-block:: bash

   python -m pytest tests
