Add a new parameter
===================

A parameter is a mapping entry (which exchanges) plus a handler (what changes). **The parameter name must be identical** in the mapping key, in ``@register_handler("...")``, in the Excel row and in the test column. A mapping entry without handler raises a ``ValueError``. See :doc:`model-structure` for the overall structure.

1. Add the mapping entry
------------------------

In :repo:`parameter_mapping.yml <simpl_minerals/config/parameter_mapping.yml>`:

.. code-block:: yaml

   parameters:
     my new parameter:
       flows:
         - material: "copper"
           activity:
             names_included: ["mining", "concentration"]
             names_excluded: ["anode"]            # optional
           technosphere exchange:
             names_included: ["diesel"]
             names_excluded: ["wastewater"]       # optional
           biosphere exchange:                    # optional
             names_included: "all"
             categories_included: ["natural resource"]   # optional

Optional keys: ``share_group`` (per parameter) and ``resource_metals`` (ore grade flows). Parameters apply in the order of this file, so place a parameter after those whose added exchanges it should also modify.

**Selecting activities and exchanges**

- ``material`` (or ``materials``) is a key of the naming convention file; ``activity`` selects activities by name; ``technosphere exchange`` and ``biosphere exchange`` select exchanges by type and name. All matching is a case-insensitive substring test. Exchange blocks only match their own type, so an activity's production exchange is never selected.
- An ``activity`` ``names_included`` entry that is a stage key (``"mining"``, ``"concentration"``, ``"purification"``, ``"refining"``) matches through its aliases (:doc:`inventories`). Any other text is a literal substring filter on activity names, e.g. ``"Al ingot production"``.
- ``activity`` ``names_excluded`` removes activities again (same syntax). ``"all"`` is a wildcard for the material, the activity ``names_included`` and the flow name.
- Selectors can combine terms: ``" + "`` (with spaces) means AND, ``" | "`` (with spaces) means OR and binds tighter than AND. A ``+`` without spaces (e.g. ``"[P+R]"``) is part of a term. Example: ``"FeNi production | ferronickel production + RKEF"`` is ``(FeNi production OR ferronickel production) AND RKEF``. Terms are literal: ``"rotary kiln"`` does not match ``Rotary-Kiln``.
- ``categories_included`` restricts an exchange block to top-level categories, e.g. ``["natural resource"]`` selects water withdrawal but not water emissions.
- ``share_group`` marks parameters that split the same original flow (tailings bioleaching and backfilling). Their shares refer to the original flow, independent of the order, and must sum to at most 1 per location. Members exclude each other's substitutes via ``names_excluded``.
- Efficiency parameters come as M/C and P/R pairs. The M/C entries exclude purification and refining activities; the P/R entries do not exclude mining and concentration, so an activity matching both only gets the P/R parameter.

2. Add the handler
------------------

In :repo:`handlers.py <simpl_minerals/transform/handlers.py>`, in the section of the Klimt et al. (2026) classification the parameter belongs to:

.. code-block:: python

   @register_handler("my new parameter")
   def apply_my_new_parameter(
       activity: dict[str, Any],
       exchange: dict[str, Any],
       activities: list[dict[str, Any]],
       parameter_value: float,
       bg_db: str | list[dict[str, Any]],
   ) -> None:
       """Reduce the matched exchange by the parameter value."""
       scale_exchange_amount(exchange, 1 - parameter_value)

The handler is called once per matched exchange and changes it in place; it returns ``None``. It may append exchanges to ``activity["exchanges"]`` or read ``activities``. Add the optional arguments ``parameter_default_value``, ``parameter_name`` or ``resource_metals`` to the signature only if needed. For all parameters except ore grade, ``parameter_value`` is the change from the default to the scenario value. The change comment on the exchange is appended automatically.

Keep the handler readable: all logic of the parameter in the handler, calling generic helpers from ``utils/`` (see :doc:`model-structure`). Parameter-specific names (dataset names, product names) are written in the handler. Exchanges added during one parameter pass are not processed again by that pass.

3. Put constants in the model variables
---------------------------------------

Baseline constants go into :repo:`model_variables.yml <simpl_minerals/config/model_variables.yml>` and are read with ``model_var("NAME")``; do not hardcode them in the handler.

4. Add inventories (only if needed)
-----------------------------------

If the parameter adds activities that the background does not contain, add a worksheet named exactly like the parameter to :repo:`additional_inventories.xlsx <simpl_minerals/data/additional_inventories.xlsx>`. The sheet is imported when the parameter is active. A sheet that several parameters use is listed in ``DEPENDENT_SHEETS_BY_PARAMETER`` in ``extract_additional_lcis.py``.

5. Document the parameter
-------------------------

Add an entry to :doc:`parameters` (handler, expected parameter name, targets, assumptions) and new sources to :doc:`references`. Add the parameter row to :repo:`empty_parameter_template.xlsx` and to the showcase workbook.

6. Add tests
------------

- ``tests/data/test_parameters.xlsx``: a row and an ``only_<parameter>`` column.
- ``tests/data/fg_test.xlsx``: target and decoy activities, if the existing ones do not cover the parameter.
- ``tests/data/background.yml``: new providers.
- ``tests/expected_changes.py``: every exchange the parameter must change, as formulas.

``test_config_consistency.py`` fails until mapping, handler, worksheet and test scenario exist.

.. code-block:: bash

   python -m pytest tests
