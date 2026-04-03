# parametrized_LCI_model_mineralsupplychain

![Python](https://img.shields.io/badge/python-3.11-blue.svg)
![License](https://img.shields.io/badge/license-BSD--3--Clause-green.svg)
![Tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)

(TODO add:
Documentation link
PyPI version (when package is published)
DOI badge (for publification))

This is a open-source Python-based parametrized model for generating life cycle inventories for mineral supply chains.

## Project Organization

```
├── docs               <- To be developed. So far a default mkdocs project; see www.mkdocs.org for details
|
└── lci_model          <- Source code for use in this project.
    |
    ├── main.py        <- Stores main function through which package can be used
    │
    ├── extract/                
    │   ├── extract_db.py                  <- Loads database in bw or ws fromat and converts to ws format
    │   └── extract_parameters.py          <- Loads parameters (user defined) from excel
    |
    ├── transform/               
    │   ├── parametrization.py          <- Identifies which activity exchange need to be modified and handler functions to modify the exchange     
    │   ├── handlers.py                 <- Stores all functions that are needed to modify exchanges amounts based on given parameter and it's value
    │   └── scenarios_to_parameters.py  <- To be created: This file will generate parameter assumptions based on input from premise (year and scenario) and potentially from other IAM variables given by premise  
    |
    ├── load/               
    │   └── export_db.py                <- Exports the modified activity database back to its orginal format 
    |
    ├── data/
    │   ├── additional_LCI.xlsx         <- To be created: Excel that imports additional activities
    |   └── scenarios_parameters.yaml   <- To be created: This file will define parameter assumptions for scenario-year combinations passed by premise.    
    |
    ├── config/                
    │   ├── parameter_mapping.yml       <- This maps which parameters apply to which activity exchange  
    |   ├── mineral_dataset_naming_convention.yml   <- This maps the name convention for stages used in the activity names
    |   └── parameters_template.xlsx    <- Template for filling assumptions per parameter              

    ├── notebooks/
    │   ├── example.ipynb               <- Shows how to use this package
    │   ├── bw_project_setup.ipynb      <- Brightway project setup
    |   └── wurst_tryout.ipynb          <- Checks if wurst runs properly (issues with latest version)
    |
    └──utils/          <- Stores utility functions
|
├── test/              <- Stores various test files
|
├── .gitignore         <- Stores what goes not on GitHub
├── environment.yml    <- Can be used to create environment
├── LICENSE            <- Open-source license if one is chosen
├── Makefile           <- Makefile with convenience commands like `make data` or `make train`
├── pyproject.toml     <- Project configuration file with package metadata for parametrized_lci_model_mineralsupplychain and configuration for tools like black
├── README.md          <- The top-level README for developers using this project.
├── setup.cfg          <- Configuration file for flake8
```

--------