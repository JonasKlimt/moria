Getting Started
===============

Installation
------------

Prerequisites
~~~~~~~~~~~~~

- Python 3.11 or higher (required due to Wurst dependency constraints)
- Conda or Mamba package manager (recommended)
- Git (for cloning the repository)

# TODO: Add .rst file for explanation how to use model in activity browser

Installation from Repository
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This package is currently distributed via GitHub. Clone the repository and install it in development mode:

**Step 1: Clone the Repository**

.. code-block:: bash

   git clone https://github.com/JonasKlimt/simpl_minerals
   cd simpl_minerals

**Step 2: Create the Conda Environment**

.. code-block:: bash

   conda env create -f environment.yml
   conda activate simpl_minerals

This creates an isolated environment with all required dependencies (Brightway2, Wurst, PyYAML, Pandas, Openpyxl, etc.).

**Step 3: Install the Package**

.. code-block:: bash

   pip install -e .

**Step 4: Verify Installation**

Run the test suite to verify everything is working:

.. code-block:: bash

   python -m pytest tests/ -v

Basic Usage
-----------

Overview
~~~~~~~~

The ``parametrize_inventories()`` function is the main entry point for applying parameter transformations to a life cycle inventory database. It supports three operation modes depending on your data source:

- **Mode 1**: Brightway database with Excel parameters
- **Mode 2**: Wurst database format with Excel parameters
- **Mode 3**: Wurst database with integrated assessment model (IAM) data from premise

Parameter Templates and Configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A blank parameter template is available at:

.. code-block:: text

   simpl_minerals/config/parameter_template.xlsx

Use this template to define your parameter assumptions. The template structure is explained in the :doc:`parameters` documentation.

Mode 1: Brightway with Excel Parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Use when**: You have a Brightway (2 or 2.5) project and want to modify it using Excel-based parameters.

.. code-block:: python

   from simpl_minerals import parametrize_inventories
   import brightway2 as bw

   # Initialize your brightway project
   bw.projects.set_current('your_bw_project')

   # Specify parameter file
   parameter_file = "path/to/your/parameter_assumptions.xlsx"

   # Apply parameters to modify the database
   updated_db = parametrize_inventories(
       fg_db="foreground_db_name",        # Your foreground database in BW
       bg_db="background_db_name",        # Your background database in BW
       excel_filepath=parameter_file,
       scenario_name="base"               # Scenario name from Excel
   )

For a complete working example, see ``notebooks/example.ipynb``.

Mode 2: Wurst Format with Excel Parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Use when**: You need to work with databases in wurst format and apply Excel-based parameters.

.. code-block:: python

   from simpl_minerals import parametrize_inventories

   # Load your database in Wurst format (list of dictionaries)
   wurst_db = [...]  # Your Wurst database

   # Specify parameter file
   parameter_file = "path/to/your/parameter_assumptions.xlsx"

   # Apply parameters
   updated_db = parametrize_inventories(
       fg_db=wurst_db,                 # Your Wurst database contianign foreground and background
       excel_filepath=parameter_file,
       scenario_name="base"            # Scenario name from Excel
   )

For a complete working example, see ``notebooks/wurst_example.ipynb``.

Mode 3: Wurst with Integrated Assessment Model (IAM) Data
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Use when**: You want to integrate scenario data from integrated assessment models via `premise <https://github.com/romainsacchi/premise>`_.

This advanced mode automatically extracts parameter values from IAM data and applies them to your database without requiring an Excel file.

.. code-block:: python

   from simpl_minerals import parametrize_inventories
   from premise import get_iam_data

   # Load IAM data (e.g., from premise)
   iam_data = get_iam_data(
       model="iam_model_you_want_to_use",
       scenario="scenario_you_want_to_use",
       year=20XX
   )

   # Load your database in Wurst format
   wurst_db = [...]  # Your Wurst database

   # Apply IAM scenarios directly
   updated_db = parametrize_inventories(
       fg_db=wurst_db,
       iam_data=iam_data
   )

For a complete example, see ``notebooks/premise_bg_test.ipynb``.