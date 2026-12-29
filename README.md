# Drought and water-stress zones for crop planning

This project uses ERA5-Land climate data for India (2000 to 2025) to find areas with drought and water stress. It calculates SPEI-3, soil moisture and temperature anomalies, groups them into four zones with K-Means, and shows the zones in a Streamlit app.

## Run the app

| Computer | Open the app | Repeat the full process |
|---|---|---|
| Windows | `Start (Windows).bat` | `Run everything (Windows).bat` |
| Mac | `Start (Mac).command` | `Run everything (Mac).command` |

Double-click the file. The first start installs Python and the packages inside the project folder and needs the internet. After that it opens straight away.

`Run everything` needs the climate data in `4_data/input`. It is in the shared zip but not in this repository because of its size. The section on the data pipeline explains how to download it.

## Folders

| Folder | What is inside |
|---|---|
| 4_data | India boundary and result tables |
| 5_code | Data pipeline: download, indicators, zones, export |
| 6_app | Streamlit app and its data |
| tools | Setup and start scripts, and package versions |

## App pages

| Page | What it does |
|---|---|
| Home | Explains the project and where to start |
| Zone map | Shows the zones for any month and compares two months |
| Season planner | Shows past stress for an area and crop season |
| Place history | Follows one place over time with a worked example |
| Example use cases | Four real planning examples |
| Evidence | Checks how well the indicators show drought |
| How it works | Explains the steps and runs the zoning live |
| Data and licence | Datasets, licences and limits |

## Run the data pipeline (optional)

This is only needed to build the results again. It downloads the climate data, so it needs a free account from the [Climate Data Store](https://cds.climate.copernicus.eu/how-to-api) and its key saved in a file called `.cdsapirc` in your home folder.

```
pip install -r tools/requirements-full.txt
cd 5_code
python run_pipeline.py download --source monthly
python run_pipeline.py pack --source monthly
```

Then open `Run everything` to build the results.

Use `--source hourly` to build the monthly values from hourly data. This takes about two days. It works one month at a time, deletes each raw file after checking it, and continues where it stopped.

The results in this repository use the monthly data.

## Run the tests

```
pip install -r tools/requirements-full.txt pytest
pytest
```

## Data and licence

| Data | Licence |
|---|---|
| [ERA5-Land monthly averaged data](https://doi.org/10.24381/cds.68d2bb30) | CC BY 4.0 |
| [ERA5-Land hourly data](https://doi.org/10.24381/cds.e2161bac) | CC BY 4.0 |
| [Natural Earth](https://www.naturalearthdata.com/) India boundary | Public domain |

Contains modified Copernicus Climate Change Service information. Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains.

## Limits

- The data comes from a climate model, not field measurements.
- Each value covers about 9 to 11 km, not a single field.
- Irrigation is not included.
- The tool supports discussion. It does not give crop advice for a farm.
