How to use the model
====================

``moria`` applies parameter assumptions from an Excel workbook to an existing life cycle inventory (LCI) database and writes the modified database(s). It runs on **any database**, foreground or background (ecoinvent, a premise database or your own inventories), as long as the activity names follow the :doc:`inventories`.

What you need from the user
---------------------------

AI agents: if one of these is missing, ask the user for it before running the model.

.. list-table::
   :widths: 22 78

   * - **Inventories**
     - The database to modify: a Brightway project with the database name (plus the background database, if it is separate), or a wurst list. Activity names must contain the material and the stage: :doc:`inventories`.
   * - **Parameter assumptions**
     - A filled copy of :repo:`empty_parameter_template.xlsx` (example: :repo:`parameter_assumptions.xlsx <notebooks/model_input/parameter_assumptions.xlsx>`). How to fill it: :doc:`parameter-excel`. All parameters: :doc:`parameters`.
   * - **Choices**
     - The mode (below), the scenario column(s) to run and the names of the output databases.

The call
--------

.. code-block:: python

   from moria import parametrize_inventories

   result = parametrize_inventories(
       fg_db="Nickel",                                   # Brightway database name or wurst list
       bg_db="ecoinvent-3.10.1-cutoff",                  # background database name (Brightway modes)
       excel_filepath="parameter_assumptions.xlsx",
       scenario_name="test all",                         # one scenario column; omit to run all
   )

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Argument
     - Meaning
   * - ``fg_db``
     - Database to modify: Brightway database name (``str``) or wurst list.
   * - ``bg_db``
     - Background Brightway database name. Not needed in wurst mode: the list is its own background.
   * - ``excel_filepath``
     - Path to the parameter workbook.
   * - ``scenario_name``
     - Scenario column to run. Default ``"all"``: every scenario column of the workbook.
   * - ``superstructure``
     - ``True`` runs superstructure mode.
   * - ``path_to_scenario_difference_file``
     - Superstructure mode only: ``.csv`` path of the scenario difference file.
   * - ``multifunctionality``
     - How multifunctionality is resolved: ``"economic allocation"`` (default) or ``"substitution"``. So far this only selects the dataset of the bioleaching activity. With ``"substitution"``, its metal co-products are credited with foreground datasets if ``fg_db`` holds all of them, otherwise with ecoinvent datasets (see :doc:`parameters`).

Choose a mode
-------------

.. list-table::
   :header-rows: 1
   :widths: 32 24 44

   * - You have
     - Mode
     - Output
   * - A Brightway database
     - `Brightway`_
     - One database ``{fg_db}_{scenario}`` per scenario
   * - A wurst list
     - `Wurst`_
     - A modified copy of the list (one scenario)
   * - A Brightway database and many scenarios to compare in ActivityBrowser
     - `Superstructure`_
     - One database ``{fg_db}_superstructure`` and a scenario difference file

All modes can run on any database, from a small foreground to a full background database. The Brightway project and the ecoinvent import are set up in :repo:`00_brightway_setup.ipynb <notebooks/00_brightway_setup.ipynb>`.

Brightway
~~~~~~~~~

Notebook: :repo:`01_brightway_example.ipynb <notebooks/01_brightway_example.ipynb>`

.. code-block:: python

   import bw2data as bd
   from moria import parametrize_inventories

   bd.projects.set_current("moria_showcase")

   parametrize_inventories(
       fg_db="Nickel",
       bg_db="ecoinvent-3.10.1-cutoff",
       excel_filepath="model_input/parameter_assumptions.xlsx",
       scenario_name="test all",     # omit to create one database per scenario column
   )

Result: a new Brightway database ``Nickel_test all``. A database of that name that already exists is overwritten.

Wurst
~~~~~

Notebook: :repo:`02_wurst_example.ipynb <notebooks/02_wurst_example.ipynb>`

.. code-block:: python

   import bw2data as bd
   import wurst as w
   from moria import parametrize_inventories

   bd.projects.set_current("moria_showcase")
   data = w.extract_brightway2_databases(["ecoinvent-3.10.1-cutoff"])  # foreground and background in one list

   modified = parametrize_inventories(
       fg_db=data,
       excel_filepath="model_input/parameter_assumptions.xlsx",
       scenario_name="test all",
   )
   w.write_brightway2_database(modified, "ecoinvent-3.10.1-cutoff & moria")

Wurst mode runs exactly one scenario: pass ``scenario_name`` unless the workbook has only one scenario column. The input list is not changed.

Superstructure
~~~~~~~~~~~~~~

Notebook: :repo:`03_superstructure_example.ipynb <notebooks/03_superstructure_example.ipynb>`

.. code-block:: python

   result = parametrize_inventories(
       fg_db="Nickel",
       bg_db="ecoinvent-3.10.1-cutoff",
       excel_filepath="model_input/parameter_assumptions.xlsx",
       superstructure=True,
       path_to_scenario_difference_file="Nickel_scenario_difference_file.csv",   # optional
   )
   result["superstructure_db"], result["scenario_difference_file"]

The `superstructure approach <https://link.springer.com/article/10.1007/s11367-021-01974-2>`_ (Steubing and de Koning, 2021) stores all scenarios in **one** database plus a **scenario difference file** that lists every exchange that differs between scenarios. Superstructure mode always spans all scenario columns. It returns a dict with ``superstructure_db`` (name of the database ``{fg_db}_superstructure``), ``scenario_difference_file`` (path of the ``.csv``, by default in ``export/scenario diff files/``) and ``sdf`` (the file as a DataFrame).

**Using the result in** `ActivityBrowser <https://activity-browser.readthedocs.io/en/latest/index.html>`_ **(AB):**

1. Open the Brightway project in AB.
2. In the Calculation Setups tab, create a setup and take the **functional units from the superstructure database** (``{fg_db}_superstructure``).
3. In the scenario tab of the setup, **upload the scenario difference file**. Each scenario column then becomes one scenario of the calculation.

Foreground and background superstructure approaches can be combined: connect your foreground inventory to a background superstructure database, follow the steps above and additionally add the background superstructure database.

Inputs in detail
----------------

- :doc:`parameter-excel`: columns, location and activity rules, default values and scenarios
- :doc:`inventories`: how the model finds the activities to modify

.. toctree::
   :hidden:

   parameter-excel
   inventories
