Parameter assumption Excel
==========================

Parameter assumptions are given in an Excel workbook.

- Template: :repo:`empty_parameter_template.xlsx`
- Example: :repo:`parameter_assumptions.xlsx <notebooks/model_input/parameter_assumptions.xlsx>` (used by the showcase notebooks)

The workbook's **README** sheet repeats the explanations below. The model reads **only the sheet named** ``parameters``. Other sheets (notes, calculations) are ignored, as long as none of them is called ``parameters``. Do not add other columns to the ``parameters`` sheet: every column that is not listed below is read as a scenario.

Columns
-------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Column
     - Content
   * - ``parameters``
     - Parameter name. Use the names of the template exactly; they are listed in :doc:`parameters`. A parameter can appear in several rows.
   * - ``activity``
     - Optional. A text that must be contained in the activity name (case-insensitive substring). The full activity name restricts the row to that one activity. Blank: all activities.
   * - ``location``
     - Optional. Must match the location of the inventory exactly (e.g. ``CN``, ``ID``, ``RoW``). Blank or ``global``: all locations.
   * - ``description``
     - What the values mean. Not used by the model.
   * - ``default``
     - Parameter value the inventories already embody (see below).
   * - scenario columns
     - One column per scenario, named freely. The model writes one modified database per scenario column. Blank or ``0``: parameter not applied.

``activity`` and ``location`` can each hold several entries separated by ``;`` (e.g. ``CN; CL`` or ``copper; nickel``). A row only applies to activities the parameter targets anyway (see :doc:`parameters`); ``activity`` and ``location`` narrow this selection down.

One parameter, several rows
---------------------------

The same parameter can be listed with different ``activity`` and ``location`` combinations. The most specific rows are applied first. An activity that has been modified by one row is **not** modified again by a less specific row of the same parameter:

1. ``activity`` **and** ``location`` given: activities matching both
2. only ``activity`` given: activities whose name contains the text
3. only ``location`` given: activities in that location
4. neither given: all remaining activities that have not been modified yet

The row order in the workbook does not matter. Listing a parameter twice for the same ``activity`` and ``location`` raises an error. Rows without a value are inactive and do not take any activity away from less specific rows.

Example (excerpt of the showcase workbook, parameter ``on-site renewable electricity``):

.. list-table::
   :header-rows: 1
   :widths: 30 30 10 10 20

   * - parameters
     - activity
     - location
     - default
     - test all
   * - on-site renewable electricity
     - EM route
     - CN
     - 0
     - 0.3
   * - on-site renewable electricity
     - Nickel (Ni) ore mining (for FeNi)
     -
     - 0
     - 1
   * - on-site renewable electricity
     -
     - CN
     - 0
     - 0.1
   * - on-site renewable electricity
     -
     -
     - 0
     - 0.5

Activities whose name contains ``EM route`` in ``CN`` get 0.3. The ``Nickel (Ni) ore mining (for FeNi)`` activity gets 1 in every location. All other ``CN`` activities get 0.1. Every remaining activity gets 0.5.

Default values
--------------

- **Ore grade parameters** need a ``default`` (the ore grade of the inventories) because the model computes the relative change from the default to the scenario ore grade. The scenario value is then the absolute ore grade (e.g. ``0.01`` for 1 %).
- **All other parameters**: a blank default counts as ``0``. With a default, the model applies the **change** from the default to the scenario value (default ``0.2``, scenario ``0.7`` means a change of ``0.5``). Scenario values below the default are not applied; a warning is printed.

Values are fractions between 0 and 1. Parameters that split the same flow (for example tailings bioleaching and backfilling) must sum to at most 1 per location.

Console feedback
----------------

While applying the parameters the model prints

- a warning for every ``activity`` text or ``location`` that matches no activity the parameter targets (each ``;``-separated entry is checked separately, so typos are found),
- the activities modified by every row with an ``activity`` text,
- a warning if a location-only row and an activity-only row hit the same activity (the activity-only row is applied).

Parameter names that are not known to the model are ignored with a warning.
