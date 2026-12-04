<p align="center">
  <img src="https://raw.githubusercontent.com/JonasKlimt/moria/main/docs/source/_static/moria_logo.svg" alt="moria logo" width="400">
</p>

# moria

[![PyPI](https://img.shields.io/pypi/v/moria-lci.svg)](https://pypi.org/project/moria-lci/)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11-blue.svg)
![License](https://img.shields.io/badge/license-BSD--3--Clause-green.svg)

`moria` (**MO**delling future mineral **R**aw material supply Imp**A**cts) is an open-source, Python-based parametrized model for life cycle inventories (LCI) of mineral supply chains. It applies parameter assumptions (ore grade, electrification, efficiency, recycled water, ...) to the mining, concentration, purification and refining activities of an existing LCI database (Brightway or wurst) and writes the modified database(s) for scenario analysis.

The SIMPL-M methodology for prospective LCA of mineral raw material supply is described in [Klimt et al. (2026)](https://doi.org/10.1007/s11367-026-02641-0). moria operationalizes this methodology. The model is described in a publication that is yet to be published (*placeholder: citation and DOI to be added*).

## Installation

moria is published on PyPI as [`moria-lci`](https://pypi.org/project/moria-lci/) and imported as `moria`. Python 3.10 or 3.11 is required (`wurst` does not support 3.12 yet).

```bash
conda create -n moria python=3.11 -c conda-forge
conda activate moria
pip install moria-lci
```

## Quick start

```python
from moria import parametrize_inventories

parametrize_inventories(
    fg_db="Nickel",                                 # Brightway database to modify
    bg_db="ecoinvent-3.10.1-cutoff",                # its background database
    excel_filepath="parameter_assumptions.xlsx",    # copy of empty_parameter_template.xlsx
    scenario_name="test all",                       # scenario column; omit to run all
)
```

This writes the database `Nickel_test all`. The model also runs on wurst lists and in superstructure mode (one superstrucutre database plus a scenario difference file for ActivityBrowser).

## Documentation

| Page | Content |
| --- | --- |
| [Installation](https://github.com/JonasKlimt/moria/blob/main/docs/source/installation.rst) | Install the model |
| [How to use](https://github.com/JonasKlimt/moria/blob/main/docs/source/how-to-use.rst) | The three modes, with example notebooks |
| [Parameter Excel](https://github.com/JonasKlimt/moria/blob/main/docs/source/parameter-excel.rst) | Fill in the parameter assumptions ([template](https://github.com/JonasKlimt/moria/blob/main/empty_parameter_template.xlsx), [example](https://github.com/JonasKlimt/moria/tree/main/notebooks/model_input/parameter_assumptions.xlsx)) |
| [Inventory conventions](https://github.com/JonasKlimt/moria/blob/main/docs/source/inventories.rst) | How the model finds the activities to modify |
| [Parameters](https://github.com/JonasKlimt/moria/blob/main/docs/source/parameters.rst) | All parameters and what they change |
| [Model structure](https://github.com/JonasKlimt/moria/blob/main/docs/source/model-structure.rst), [Add a parameter](https://github.com/JonasKlimt/moria/blob/main/docs/source/add-parameter.rst) | For developers |


## Example notebooks

In [`notebooks/`](https://github.com/JonasKlimt/moria/tree/main/notebooks):

- `00_brightway_setup.ipynb`: set up a Brightway project with ecoinvent and the showcase foreground
- `01_brightway_example.ipynb`: Brightway mode
- `02_wurst_example.ipynb`: wurst mode
- `03_superstructure_example.ipynb`: superstructure mode

## License

BSD 3-Clause License, see [LICENSE](https://github.com/JonasKlimt/moria/blob/main/LICENSE).
