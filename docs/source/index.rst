parametrized_LCI_model_mineralsupplychain
==========================================

.. image:: https://img.shields.io/badge/python-3.11-blue.svg
   :alt: Python 3.11

.. image:: https://img.shields.io/badge/license-BSD--3--Clause-green.svg
   :alt: License

Welcome to the documentation for **parametrized_LCI_model_mineralsupplychain**, an open-source Python-based parametrized model for generating life cycle inventories (LCI) for mineral supply chains.

This package allows users to modify life cycle inventory data through a set of configurable parameters, enabling the exploration of various sustainability scenarios in mineral extraction, processing, and supply.


Quick Links
-----------

- :doc:`getting-started` - Get up and running with the project
- :doc:`parameters` - Comprehensive documentation of all available parameters
- :doc:`references` - Bibliographic references and short keys
- :doc:`api` - API reference for developers

Table of Contents
-----------------

.. toctree::
   :maxdepth: 2
   :caption: User Guide

   getting-started
   parameters
   references

.. toctree::
   :maxdepth: 2
   :caption: Developer Reference

   api

Project Organization
--------------------

The project is organized as follows:

- **lci_model/** - Main source code
   - **extract/** - Extract and load LCI data from databases
   - **transform/** - Apply parameter-based transformations
   - **load/** - Export modified databases
   - **utils/** - Utility functions for data processing
   - **config/** - Configuration files for parameters and aliases

- **tests/** - Unit tests for all modules
- **notebooks/** - Jupyter notebooks for examples and prototyping
- **docs/** - Documentation source files

For more information about the project structure, see the `README <https://github.com/>`_.

Indices and Tables
------------------

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
