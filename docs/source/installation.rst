Installation
============

Requirements
------------

- Python **3.11** (``wurst`` does not support Python 3.12 yet)
- conda or mamba (recommended)

Install
-------

1. Create and activate an environment:

   .. code-block:: bash

      conda create -n simpl_minerals python=3.11 -c conda-forge
      conda activate simpl_minerals

2. Install the package (this also installs Brightway 2.5, ``wurst``, ``pandas`` and the other dependencies):

   .. code-block:: bash

      pip install simpl_minerals

3. Check the installation:

   .. code-block:: bash

      python -c "import simpl_minerals"

The model is ready for use. Continue with :doc:`how-to-use`.

Development install
-------------------

To work on the model itself, install it from the repository instead:

.. code-block:: bash

   git clone https://github.com/JonasKlimt/simpl_minerals
   cd simpl_minerals
   conda env create -f environment.yml
   conda activate simpl_minerals
   pip install -e .
   python -m pytest tests

The tests run without ecoinvent.

**For developers:** :doc:`model-structure` · :doc:`add-parameter` · :doc:`api`
