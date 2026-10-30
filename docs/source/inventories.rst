Inventory conventions
=====================

How activities are found
------------------------

The model selects activities by their **name**. For a parameter, an activity is modified when its name contains

1. an alias of the **material** the parameter targets (e.g. copper, nickel, aluminium), and
2. an alias of the **stage** the parameter targets: mining, concentration, purification or refining.

Matching is a case-insensitive substring test. Two-letter element symbols are matched at a word start (``" Al "`` matches ``Al ingot production`` but not ``Coal ingot``).

The aliases are defined in :repo:`mineral_dataset_naming_convention.yml <simpl_minerals/config/mineral_dataset_naming_convention.yml>`. Examples (aliases with a leading or trailing space are shown in quotes):

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Stage
     - Aliases (excerpt)
   * - mining
     - ``mining``, ``mine operation``, ``extraction``, ``[M]``, ``[M+``
   * - concentration
     - ``concentration``, ``beneficiation``, ``[C]``, ``[C+``, ``+C]``
   * - purification
     - ``purification``, ``smelting``, ``[P]``, ``[P+``, ``+P]``
   * - refining
     - ``refining``, ``refinery``, ``production``, ``[R]``, ``+R]``

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Material
     - Aliases (excerpt)
   * - copper
     - ``Copper``, ``" Cu "``, ``"(Cu) "``
   * - nickel
     - ``Nickel``, ``" Ni "``, ``"(Ni) "``, ``"FeNi "``, ``"NPI "``, ``"NiSO4 "``
   * - aluminium
     - ``Aluminium``, ``" Al "``, ``"Alumina "``, ``Hall-Heroult``

The same file lists lithium, lead, zinc, gold, manganese and PGM. To support another naming style or mineral, add aliases there (:doc:`model-structure`).

What the inventories must look like
-----------------------------------

- The activity name contains the **material it produces** and the **stage** it represents. The showcase uses ``[M+C] Nickel (Ni) ore mining and concentration (for NPI)``: the tag in brackets names the stage (``M`` mining, ``C`` concentration, ``P`` purification, ``R`` refining; combined with ``+``), followed by the material.
- For the model to work as intended, the supply chain should be separated **at least into mining/concentration and refining/purification activities**. Parameters that act on only one of these groups (for example ore grade or the efficiency parameters ``M/C`` and ``P/R``) cannot be applied otherwise.
- Parameters that add new technologies (for example hydrogen or heat pumps) link the added inputs to the background database by name, reference product and location. The background should therefore use ecoinvent-style dataset names.

The model was designed to run on ecoinvent mineral raw material production activities and on the inventories collected by Lai et al. (2025) (`Zenodo <https://zenodo.org/records/15075067>`_, see :doc:`references`).

Check the match
---------------

When reading the database, the model prints ``Matched X/Y activities to mineral processing stages and materials.`` A low number is the usual reason why a run changes nothing: rename the activities or extend the aliases in the naming convention file.
