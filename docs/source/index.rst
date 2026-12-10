moria
==============

.. image:: https://img.shields.io/badge/python-3.11-blue.svg
   :alt: Python 3.11

.. image:: https://img.shields.io/badge/license-BSD--3--Clause-green.svg
   :alt: License

``moria`` (MOdelling future mineral Raw material supply ImpActs) is an open-source, Python-based parametrized model for life cycle inventories (LCI) of mineral supply chains. It applies parameter assumptions (for example ore grade, electrification, efficiency or recycled water) to the mining, concentration, purification and refining activities of an existing LCI database and writes the modified database(s) for scenario analysis.

Start here
----------

1. :doc:`installation`: install the model
2. :doc:`how-to-use`: run it on a Brightway or wurst database, or in superstructure mode
3. :doc:`parameters`: all parameters and what they change

Citation
--------

The SIMPL-M methodology for prospective LCA of mineral raw material supply is described in Klimt et al. (2026), https://doi.org/10.1007/s11367-026-02641-0. moria operationalizes this methodology. The model is described in a publication that is yet to be published (*[placeholder: citation and DOI to be added]*). See :doc:`references` for the literature behind the parameters.

.. toctree::
   :maxdepth: 2
   :caption: User guide

   installation
   how-to-use
   parameters

.. toctree::
   :maxdepth: 2
   :caption: Developer guide

   model-structure
   add-parameter
   api

.. toctree::
   :maxdepth: 1
   :caption: Literature

   references

.. toctree::
   :caption: Links

   GitHub repository <https://github.com/JonasKlimt/moria>
