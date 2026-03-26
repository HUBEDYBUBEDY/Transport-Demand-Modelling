# Open Source Transport Demand Model for Rail in Great Britain
by Theodore Colbert

## Description
The [National Transport Model (NTM)](https://www.gov.uk/government/collections/transport-appraisal-and-modelling-tools) provides an extensive forecast of the demand for different modes of transport across the country, up to 2051. However, there are not any publicly available tools that can be used to analyse the performance of existing infrastructure and public transport networks in meeting this demand. Therefore, to inviestigate this possibility, I propose designing an automated system based on the NTM to calculate the demand for rail trips on a national level, and allocate this demand to the existing stations. We will investigate whether an implementation of NTM can be achieved using open source methods and publicly available data, and compare the performance to similar existing models. Then, we will investigate whether the trips predicted by our model can be accurately assigned to stations, compared to the actual recorded entry exists by the Office of Rail and Road. If possible, this would form the basis of an open-source tool that could be used to analyse the demand on the existing rail network and compare it to actual network capacity, up to 2051.

## Installation

### Python

To run the modelling programs you will need Python 3 installed. Then run the following commands:
```
pip3 install pandas
pip3 install pyshp
```

## Usage

The model is split into various components, each of which can be modified and run independently using python. To run the script for any component, open a terminal at the root directory and run the following:
```
python3 <script>.py <arguments>
```

### shared.py

There are a number of classes, types, and shared helper functions that are used accross python scripts. These are specified as a shared library in `shared.py`.

### trip_end.py

Our model is based on the [National Transport Model (NTM)](https://www.gov.uk/government/collections/transport-appraisal-and-modelling-tools), which uses input trip-end data from the [National Trip End Model (NTEM)](https://www.data.gov.uk/dataset/11bc7aaf-ddf6-4133-a91d-84e6f20a663e/national-trip-end-model-ntem). For a sample of geographical 'zones' on a map, this forecasts the number of trips coming out of each zone (origin/production), and the number of trips coming into each zone (destination/attraction) during the course of a day, up to 2051. First, the data is generated for a specified sample of zones and year, then saved to a csv file using [TEMPro](https://www.gov.uk/government/publications/tempro-downloads). We can also adjust the time of day here, such as specifying trips at peak, off-peak or inter-peak times during a weekday, weekend or simply average over these values to get the total trips for a typical day.

The csv source files are specified in `trip_end_data/`. We parse these files using `trip_end.py` as follows:
```
python3 trip_end.py
```
where the source file is specified in `main()`.

### zone_info.py

As mentioned above, the NTEM provides trip-end data for a number of geographical zones in the UK. These are based on the [Middle layer Super Output Areas (MSOAs)](https://www.ons.gov.uk/methodology/geography/ukgeographies/censusgeographies/census2021geographies), as specified by the Office of National Statistics (ONS) for their Census data. The geographical boundaries of these zones are specified in [NTEM shapefiles](https://www.data.gov.uk/dataset/9a7501fb-4524-4171-ab9c-fc431eae538e/visual-boundaries-for-the-national-trip-end-model-ntem), and the corresponding data is obtained from the 2011 ONS Census.

`zone_info.py` provides a number of functions to parse the shapefiles and calculate the geographical area and centroid for each zone. Then, we parse the ONS data to collate associated information about each zone, including the:
- Name
- Local Authority
- Region
- Rural Urban Code (RUC)
- Population
- Population Density

We then use a combination of this data to calculate a 'type' for each zone, which are specified to match the NTM. We classify zones into 17 distinct types as follows:
- 1: Central London
- 2: Inner London
- 3: Outer London
- 4: N & E Central Conurbation
- 5: West Central Conurbation
- 6: N & E Conurbation Surrounds
- 7: West Conurbation Surrounds
- 8: N & E Urban Big
- 9: West Urban Big
- 10: South Urban Big
- 11: (Not Defined)
- 12: N & E Urban Large
- 13: West Urban Large
- 14: South Urban Large
- 15: (Not Defined)
- 16: Urban Medium
- 17: Smaller Urban & Rural

Finally, we write the results to a shapefile and corresponding info csv for a given region (e.g. 'NW' for North West, 'GB' for the whole of Great Britain).

This process can be run using `zone_info.py` as follows:
```
python3 zone_info.py
```
where the input region is specified in `main()`.

The source NTEM shapefiles are found under `shapefiles/zones/`, and ONS Census data is found under `zone_data/zone_types`. The zone centroids for a given region are output to `shapefiles/centroids/`, and the corresponding info csvs are output to `zone_data/`.

### tdm.py

Here, we perform the actual transport demand modelling process using the source trip-end data generated in `trip_end.py`, and corresponding zone data generated in `zone_info.py`. We follow a similar process to the NTM, which is outlined in more detail in the report. The model is split logically over a number of components, to allow the corresponding data to be generated individually in advance:
- `distance.py` is used to generate matrices specifying the distance and corresponding distance band between zone centroids in a given region, and save the values to a csv under `model_data/distances/`.
- `size.py` is used to generate the origin weights and max origin weights for a given trip-end file, which are used to generate the size terms, and save the values to a csv under `model_data/size`.
- `rail.py` specifies functions used to determine the disutility of travel between two zones, and store the values in a precalculated matrix for fast runtime access
- `parameters.py` specifies functions used to read the sensitivity parameter tables and generate an overall value for use in the model according to the mode travel purpose distribution (this has already been generated for rail and works for all regions/trip-end models)

Therefore, for a complete run of the model for a given trip-end dataset and region, we must first:
1. Ensure the trip-end data has been parsed using `trip_end.py`
2. Ensure the region zone info has been parsed using `zone_info.py`
3. Ensure the region distance band matrices have been generated using `distance.py`
4. Ensure the trip-end origin and max origin weights have been generated using `size.py`

where we specify the source files or region in the corresponding `main()` function of each Python script. Once these have been run for a given source file or region, they do not have to be run again, as the data has been saved to a csv which is read in by `tdm.py`.

Now, we run the model by first creating a `TripModel` instance for the given trip-end dataset and region. Then we call either:
- `TripModel.get_all_trips_I_L` to generate a matrix specifying the total number of daily trips from each origin zone over each distance band
- `TripModel.get_all_trips_I_J` to generate a matrix specifying the number of daily trips between each zone pair

An example of this usage has been provided in `tdm.main()`.

### calibration.py

This script is used to calibrate the model by generating a matrix of daily trips by each NTM distance band across all zones using `TripModel.get_all_trips.I_L`, aggregates the results for each distance band over all zones, then extrapolates to get trips over a whole year. Finally, it parses data from the [National Transport Survey (NTS)](https://www.gov.uk/government/statistical-data-sets/nts03-modal-comparisons) into a form that is directly comparable with the values generated by the model. This can be used as a measure of accuracy in the model predictions for trips of different lengths. An example implementation of this pipeline is commented in main `main()`.

By default, `calibration.py` is setup to perform simulated annealing, where we repetedly run the model for a set number of iterations, randomly adjusting the `speed`, `interchange` or `cost` parameters by a small margin each time, and accepting or rejecting the changes if they improve or worsen the accuracy when compared to the NTS results. This can be run by using the following command:
```
python3 calibration.py (-N _) (-r) (-c _)
```
where:
- `-N`: starts a new run for the specified number of iterations
- `-r`: resumes an existing run
- `-c`: specifies the number of cores to use in multiprocessing (default 6)

The relevant files are stored under `calibration_data/distance_band_model/` where:
- `reference_data/` stores the raw and parsed NTS data
- `results/` stores the results tables for manual runs, and simulated annealing
- `params/` stores the logs which specify which parameters were used in each simulated annealing run

### stations.py

This script is used to test the performance of the model in a real world application - assigning predicted trips between origin/destination zones to the corresponding rail stations used for that trip. The model first parses estimates for the number of entries and exits for each station, provided by the [Office of Rail and Road (ORR)](https://dataportal.orr.gov.uk/statistics/usage/estimates-of-station-usage/). Then, it reads in a trip matrix csv generated by the model (which can be obtained using `optimisation.py` below), and assigns the trips from/to each zone using one of the following methods:
- Nearest Assignment: where all zone trips are assigned to the nearest station
- Weighted Nearest Assignment: where zone trips are assigned across the nearest `n` stations within a distance threshold `d`, weighted proportionally by entry/exits from the ORR data (i.e. more trips assigned to stations with more entry/exits)

Example implementations of this pipeline are commented in `main()`.

By default, `stations.py` is setup to perform simulated annealing for the weighted assignment model, where we repetedly run the model for a set number of iterations, randomly adjusting the parameters `n`, `d` by a small margin each time, and accepting or rejecting the changes if they improve or worsen the accuracy when compared to the ORR data. This can be run by using the following command:
```
python3 stations.py (-N _) (-r) (-c _)
```
where:
- `-N`: starts a new run for the specified number of iterations
- `-r`: resumes an existing run
- `-c`: specifies the number of cores to use in multiprocessing (default 6)

The relevant files are stored under `calibration_data/station_assignment/` where:
- `reference_data/` stores the raw and parsed estimated station entry/exits
- `results/` stores the results tables for manual runs, and simulated annealing
- `params/` stores the logs which specify which parameters were used in each simulated annealing run

### optimisation.py

This script is used to directly run the model for distance band or trip matrix generation, to analyse the performance in terms of speed and memory usage. It can be setup as a task in vscode to analyse the performance of specific methods called from `tdm.py` during model generation (although this only works for a single core as subprocesses cannot be traced). It also provides a quick method to run the model for a given parameter set and save the results for analysis:
```
python3 optisation.py (-s _) (-r _) -t _ (-c _) (-p _)
```
where:
- `-s`: specifies the source file (default "gm_rail_2025")
- `-r`: specifies the region (default "NW")
- `-t`: specifies the test name to save the results
- `-c`: specifies the number of cores to use in multiprocessing
- `-p`: specifies whether to use the 'base' parameters or 'best' parameters in the simulated annealing logs

### graphing.py

This script is used to generate graphs of the simulated annealing logs generated by `calibration.py` and `stations.py`:
```
python3 graphing.py -t _ -s _ -e _
```
where:
- `-t` specifies the type of graph from:
  - `d_diff` for % diff in distance band model
  - `d_split_diff` for % diff split over distance bands
  - `speed` for speed parameter over each distance band
  - `interchange` for interchange parameter over each distance band
  - `cost` for cost parameter over each distance band"
  - `s_diff` for % diff in weighted station assignment model
  - `n` for 'n' parameter in weighted station assignment
  - `d` for 'd' paremeter in weighted station assignment
- `-s` specifies the log start index
- `-e` specifies the log end index

The graphs are output to the corresponding `graphs/` directory under either `calibration_data/distance_band_model/` or `calibration_data/station_assignment/`.

### testing.py

This is a scratch file used for testing concepts before use in code, or ensuring the results generated across different modules are as expected. It is not used in any other module.

### tdm.qgz

This is a [QGIS](https://qgis.org/) used to view the [NTEM zones](https://www.data.gov.uk/dataset/9a7501fb-4524-4171-ab9c-fc431eae538e/visual-boundaries-for-the-national-trip-end-model-ntem) and the existing National Rail network of tracks and stations in Great Britain on a map, which is sourced from [OpenStreetMap](https://wiki.openstreetmap.org/wiki/Main_Page). We can also view the generated centroids and types for each zone, and the assignment of trips to stations generated in the model.

