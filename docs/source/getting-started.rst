Getting Started
===============

Installation
------------

Prerequisites
~~~~~~~~~~~~~

- Python 3.11 or higher
- pip or conda package manager

Installation from Source
~~~~~~~~~~~~~~~~~~~~~~~~

# TODO: via conda-forge or pypi

Clone the repository and install the package in development mode:

.. code-block:: bash

   git clone <repository-url>
   cd parametrized_lci_model_mineralsupplychain
   pip install -e .

Or using conda:

.. code-block:: bash

   conda env create -f environment.yml
   conda activate parametrized_lci_model

Basic Usage
-----------

The update_metals() function is the main entry point for applying parameter transformations to a life cycle inventory database.
The template for the parameter excel can be found in the #TODO  folder.

Example usage:
#TODO: update and add wurst usage
~~~~~~~

.. code-block:: python

   from lci_model import update_metals

   # Initialize your brightway database
   bd.projects.set_current('your_bw_project')

   # Specify location of your parameter assumptions excel file
   parameter_file = "path/to/your/parameter_assumptions.xlsx"

   # Update the metals LCI database with parameters
   updated_db = update_metals(
       fg_db="foreground database name in your bw project to be modified",
       bg_db="background database name in your bw project",
       excel_filepath=parameter_file,
       scenario_name="name of the scenario defined in the excel file"
   )

Next Steps
----------

- Read the :doc:`parameters` documentation to understand all available parameters
- Check the notebooks directory for example usage patterns

