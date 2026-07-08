API Reference
=============

Core Modules
------------

Main Module
~~~~~~~~~~~

.. automodule:: simplm_parametrization.main
   :members:
   :undoc-members:
   :show-inheritance:

Extract Module
~~~~~~~~~~~~~~

Database Extraction
^^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.extract.extract_db
   :members:
   :undoc-members:
   :show-inheritance:

Parameter Extraction
^^^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.extract.extract_parameters
   :members:
   :undoc-members:
   :show-inheritance:

Additional LCI Extraction
^^^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.extract.extract_additional_lcis
   :members:
   :undoc-members:
   :show-inheritance:

Transform Module
~~~~~~~~~~~~~~~~

Parametrization
^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.transform.parametrization
   :members:
   :undoc-members:
   :show-inheritance:

Parameter Handlers
^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.transform.handlers
   :members:
   :undoc-members:
   :show-inheritance:

Load Module
~~~~~~~~~~~

.. automodule:: simplm_parametrization.load.export_db
   :members:
   :undoc-members:
   :show-inheritance:

Utility Modules
~~~~~~~~~~~~~~~

Database Modification
^^^^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.utils.db_modification_utils
   :members:
   :undoc-members:
   :show-inheritance:

Energy Conversion
^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.utils.energy_conversion_utils
   :members:
   :undoc-members:
   :show-inheritance:

Reductant Conversion
^^^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.utils.reductant_conversion_utils
   :members:
   :undoc-members:
   :show-inheritance:

Renewables Utilities
^^^^^^^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.utils.renewables_utils
   :members:
   :undoc-members:
   :show-inheritance:

Load Utilities
^^^^^^^^^^^^^^

.. automodule:: simplm_parametrization.utils.load_utils
   :members:
   :undoc-members:
   :show-inheritance:

Data Structures
---------------

The project uses dictionary-based representations following the wurst format for activities and exchanges:

**Activity Dictionary:**

.. code-block:: python

   {
       'name': str,
       'reference product': str,
       'location': str,
       'unit': str,
       'type': str,  # 'process' or 'product'
       'exchanges': List[Dict],  # List of exchanges
       # Additional metadata...
   }

**Exchange Dictionary:**

.. code-block:: python

   {
       'name': str,
       'amount': float,
       'unit': str,
       'type': str,  # 'technosphere', 'biosphere', etc.
       'input': Tuple[str, str],  # (database, code)
       # Additional metadata...
   }

Configuration Files
-------------------

Parameter Mapping
~~~~~~~~~~~~~~~~~

Location: ``simplm_parametrization/config/parameter_mapping.yml``

Defines which parameters apply to which activities and exchanges:

.. code-block:: yaml

   parameters:
     parameter_name:
       flows:
         - material: material_name|all
           stage: [list of stages]|all
           technosphere:
             names_included: [search_string, ...]|all
             names_excluded: [exclusion_string, ...]  # optional
           biosphere:
             names_included: [search_string, ...]|all
             names_excluded: [exclusion_string, ...]  # optional

Stage Aliases
~~~~~~~~~~~~~

Location: ``simplm_parametrization/config/mineral_dataset_naming_convention.yml``

Maps activity name conventions to standard stage names for consistent parameter application.
