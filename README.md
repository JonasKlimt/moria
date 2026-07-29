# simpl_minerals

![Python](https://img.shields.io/badge/python-3.11-blue.svg)
![License](https://img.shields.io/badge/license-BSD--3--Clause-green.svg)

This is an open-source Python-based parametrized model for generating life cycle inventories for mineral supply chains. The model enables parametrization of key processes in mining, concentration, purification, and refining stages based on the SIMPL-M approach [Klimt et al., 2026] (https://doi.org/10.1007/s11367-026-02641-0), with support for scenario-based analysis using [premise](https://github.com/romainsacchi/premise) for integrated assessment model (IAM) data.

## Features

(TODO add:
Documentation link
PyPI version (when package is published)
DOI badge (for publication))

## Project Organization

The following describes only the core extract > transform > load scripts of the model.
Utilities, test, notebooks, config files, etc. are excluded.

```
├── simpl_minerals
    |
    ├── main.py        <- Stores main function through which package can be used
    │
    ├── extract/                
    │   ├── extract_db.py                   <- Extracts database in bw or ws fromat and converts to ws format
    │   ├── extract_parameters.py           <- Extracts parameters from excel provided by the user
    │   ├── extract_iam_parameters.py       <- Extracts parameters from iam variables provided by premise
    │   └── extract_additional_lcis.py      <- Extracts additional inventories used to apply parameters and adds them to the database
    |
    ├── transform/               
    │   ├── parametrization.py          <- Identifies which activity exchange need to be modified by a specific parameter
    │   └── handlers.py                 <- Stores all handler functions that specify how a parameter is applied to an activity exchange 
    |
    ├── load/               
    │   └── export_db.py                <- Exports the modified activity database back to its orginal format 
    |
    ├── data/
    |   └── additional_LCI.xlsx         <- Excel that stores all the additional inventories that are added to apply parameters
    |
    └── config/
        └── parmaeter_template.xlsx     <- Excel template to give user specific assumptions to parameters
```

--------

## Installation

### Prerequisites

- Python 3.11 (required by Wurst dependency; see [Wurst documentation](https://github.com/IndEcol/wurst))
- Conda or Mamba package manager (recommended for dependency management)
- Git (for cloning the repository)

### Install from Repository

Clone the repository and install the package in development mode:

```bash
# Clone the repository
git clone https://github.com/JonasKlimt/simpl_minerals
cd simpl_minerals

# Create and activate conda environment
conda env create -f environment.yml
conda activate simpl_minerals

# Install package in editable mode (development mode)
pip install -e .
```

## Quick Start

### 1. Set up Brightway or wurst database

Before using the model, you need to set up a brightway project or a wurst database the model can be called on.
The model works with both brightway 2 and 2.5.

### 2. Parameter Template

Create your own parameter assumptions.
A blank parameter template is available at:
```
simpl_minerals/config/parameter_template.xlsx
```

Use this template to define your parameter assumptions. Refer to the "info" sheet and the "description" column in the "parameters" sheet, or the [Parameters](docs/source/parameters.rst) documentation for detailed information.

The scenario name currently set to "base" will be used to identify which scenario should be used for parametrization.

### 3. Basic Usage

The main entry point is the `parametrize_inventories()` function, which applies parameter transformations to a life cycle inventory database:

 Using the model on a brightway project
```python
from simpl_minerals import parametrize_inventories
import brightway2 as bw

# Initialize your brightway project
bw.projects.set_current('your_bw_project')

# Calling the function will create a new brightway databased with the parametrized activites
updated_db = parametrize_inventories(
    fg_db="foreground_db",          # Your foreground database in BW
    bg_db="background_db",          # Your background database in BW
    excel_filepath="parameters.xlsx",
    scenario_name="base"            # if scenario_name=None the model will loop through all scenarios
)
```

Using the model on a wurst database
```python
from simpl_minerals import parametrize_inventories
import brightway2 as bw
import wurst as ws

# Generate your wurst database, e.g.:
bw.projects.set_current('your_bw_project')
data = ws.extract_brightway2_databases(["your_database"]) # all foreground and background activites are expected in this database

# Calling the function will give back a modified copy of the wurst datbase
modified_db = parametrize_inventories(fg_db=data, excel_filepath=test_parameter_excel, scenario_name=test_scenario)

# Continue with your workflow, e.g.:
ws.write_brightway2_database(modified_db, "premise_to_bw_test_01")

```



Using the model in superstructure mode

Superstructure mode (Mode 4) requires the same Brightway inputs as Mode 1 (`fg_db` as a
database name, `excel_filepath`, and `bg_db`). Instead of writing one database per scenario,
it writes a single base database plus a scenario difference file describing every exchange
that differs between scenarios.
```python
from simpl_minerals import parametrize_inventories
import brightway2 as bw

# Initialize your brightway project
bw.projects.set_current('your_bw_project')

# Superstructure mode always spans all scenarios defined in the parameter file
result = parametrize_inventories(
    fg_db="foreground_db",
    bg_db="background_db",
    excel_filepath="parameters.xlsx",
    superstructure=True,
    path_to_scenario_difference_file="scenario_difference_file.csv"  # optional
)

# result is a dict with keys 'superstructure_db', 'scenario_difference_file' and 'sdf'
```

### 4. Integration with IAM Data

For scenario-based analysis using integrated assessment model data from [premise](https://github.com/romainsacchi/premise):

```python
# TODO: exemplary usage within premise
```

See `notebooks/(...).ipynb` (# TODO: update) for a complete example.

## Documentation

- [Getting Started Guide](docs/source/getting-started.rst) - Detailed setup and usage instructions
- [Parameters Documentation](docs/source/parameters.rst) - Available parameters and their effects
- [API Documentation](docs/source/api.rst) - Module and function reference
- [References](docs/source/references.rst) - Literature citations

To build the full documentation locally:

```bash
cd docs
python -m sphinx -M html source build -c .
```

Then open `_build/html/index.html` in your browser.

## Example Notebooks

Several example notebooks are provided in `notebooks/`:

- `example.ipynb` - Usage example with brightway
- `wurst_example.ipynb` - Usage example with wurst
- `multi_market_exemplary_analysis.ipynb` - Using the model to create multiple modified databases for multiple RM markets
- `single_route_exemplary_analysis.ipynb` - Using the model to create multuple modified databases for a single production route
- `wurst_iam_example.ipynb` - Mock example of how model would run when being passed input from premise

## Requirements

The package requires:

- **Bw2data, Bw2io, Bw2calc, Bw2analyzer**: Brightway2 packages
- **Wurst**: Database manipulation for LCA
- **PyYAML**: Configuration file handling
- **Pandas**: Data manipulation
- **Openpyxl**: Excel file handling
- **Xarray**: Data manipulation
- **Numpy**: Data manipulation

Optional dependencies for development:

- **pytest, pytest-mock**: Running tests

Optional dependencies for documentation:

- **sphinx, sphinx-rtd-theme**

See `environment.yml` for the complete environment specification.

## License

This project is licensed under the **BSD 3-Clause License** - see the [LICENSE](LICENSE) file for details.
