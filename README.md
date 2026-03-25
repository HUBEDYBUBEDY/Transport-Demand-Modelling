# Transport Demand Modelling Investigation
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

### trip_end

Our model is based on the [National Transport Model (NTM)](https://www.gov.uk/government/collections/transport-appraisal-and-modelling-tools), which uses input trip-end data from the [National Trip End Model (NTEM)](https://www.data.gov.uk/dataset/11bc7aaf-ddf6-4133-a91d-84e6f20a663e/national-trip-end-model-ntem). For a sample of regional 'zones' on a map, this forecasts the number of trips coming out of each zone (origin/production), and the number of trips coming into each zone (destination/attraction) during the course of a day, up to 2051. First, the data is generated for a specified sample of zones and year, then saved to a csv file using [TEMPro](https://www.gov.uk/government/publications/tempro-downloads). We can also adjust the time of day here, such as specifying trips at peak, off-peak or inter-peak times during a weekday, weekend or simply average over these values to get the total trips for a typical day.

Finally, we parse the csv using `trip_end.py` as follows:
```
python3 trip_end.py
```
where the source file is specified in `main()`.

We can also parse the station entry/exit data csv here, as provided by the [Office of Rail and Road (ORR)](https://dataportal.orr.gov.uk/statistics/usage/estimates-of-station-usage/). This gives the total recorded entries and exists into/out of each station in the National Rail network for a given year, and can be used as a measure of the number of people travelling through the station in our model.

To select the functionality, uncomment the required code in `main()`, then run the script as before.

### zone_info



## Visualisation

We can use [QGIS](https://qgis.org/) to view the [NTEM zones](https://www.data.gov.uk/dataset/9a7501fb-4524-4171-ab9c-fc431eae538e/visual-boundaries-for-the-national-trip-end-model-ntem) on a map, sourced from [OpenStreetMap](https://wiki.openstreetmap.org/wiki/Main_Page).

