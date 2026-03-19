# sage-simulation-2025
Repo for Sage Simulation Journal 2025

## Description
### Datasets
- `Szenarien.zip`: raw data from MATLAB simulation.
- `matlab_data`: raw MILP solutions from MATLAB in Json format.
- `raw_csv`: raw CSV files for the MILP solutions converted from Json files.
- `processed`: preprocessed raw CSV files.
- `fitness_matrices`: stores the fitness matrices
- `precision_matrices`: stores the precision matrices

### Models
Learned local Petri nets are store in folder `petri_nets`. 

## Setup
Add virtural environment and depedencies
```bash
uv sync
```

Experiments can be found in corresponding Jupyternotebooks.
- cross_model_validation_fitness.ipynb
- cross_model_validation_precision.ipynb
- example_jssp.ipynb