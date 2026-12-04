Installation
============

Requirements
------------

- Python **3.10 or 3.11** (``wurst`` does not support Python 3.12 yet)
- a separate environment (conda, mamba or ``venv``)

Install
-------

moria is published on PyPI as `moria-lci <https://pypi.org/project/moria-lci/>`_.
The package is installed as ``moria-lci`` and imported as ``moria``.

1. Create and activate an environment, for example with conda:

   .. code-block:: bash

      conda create -n moria python=3.11 -c conda-forge
      conda activate moria

2. Install the package with pip (this also installs the Brightway 2.5 packages, ``wurst``,
   ``pandas`` and the other dependencies):

   .. code-block:: bash

      pip install moria-lci

3. Check the installation:

   .. code-block:: bash

      python -c "import moria; print(moria.__version__)"

The model is ready for use. Continue with :doc:`how-to-use`.

Upgrade
-------

.. code-block:: bash

   pip install --upgrade moria-lci

Development install
-------------------

To work on the model itself, install it from the repository instead:

.. code-block:: bash

   git clone https://github.com/JonasKlimt/moria
   cd moria
   conda env create -f environment.yml
   conda activate moria
   pip install -e .
   python -m pytest tests

The tests run without ecoinvent.

**For developers:** :doc:`model-structure` · :doc:`add-parameter` · :doc:`api`
