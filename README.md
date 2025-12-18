# parametrized_LCI_model_mineralsupplychain

<a target="_blank" href="https://cookiecutter-data-science.drivendata.org/">
    <img src="https://img.shields.io/badge/CCDS-Project%20template-328F97?logo=cookiecutter" />
</a>

This is a open-source Python-based parametrized model for generating life cycle inventories for mineral supply chains.

## Project Organization

```
├── docs               <- To be developed. So far a default mkdocs project; see www.mkdocs.org for details
|
└── lci_model          <- Source code for use in this project.
    |
    ├── main.py        <- Stores main function through which package can be used
    │
    ├── load/                
    │   ├── load_db.py                  <- Loads database in bw or ws fromat and converts to ws format
    │   ├── load_parameters.py          <- Loads parameters (user defined) from excel          
    │   └── scenarios_to_paramters.py   <- To be developed: will take scenario name and year (from premise)
    |                                                       to create parameter assumptions
    |
    ├── transform/               
    │   ├── parametrization.py          <- Identifies which activity exchange need to be modified and calls
    |   |                                  handler functions to modify the exchange     
    │   └── handlers.py                 <- Stores all functions that are needed to modify exchanges amounts
    |                                      based on given parameter and it's value
    |
    ├── export/               
    │   └── export_db.py                <- Exports the modified activity database back to its orginal format 
    |
    ├── data/
    │   ├── additional_LCI.xlsx         <- To be created: excel that imports additional activities
    |   └── scenarios_parameters.yaml   <- To be created: his file will define parameter assumptions for scenario-year combinations
    |                                      passed by premise.    
    |
    ├── config/                
    │   ├── parameter_mapping.yml       <- This maps which parameters apply to which activity exchange  
    |   ├── stage_aliases_mapping.yml   <- This maps the name convention for stages used in the activity names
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
├── pyproject.toml     <- Project configuration file with package metadata for 
│                         parametrized_lci_model_mineralsupplychain and configuration for tools like black
├── README.md          <- The top-level README for developers using this project.
├── setup.cfg          <- Configuration file for flake8
```

--------