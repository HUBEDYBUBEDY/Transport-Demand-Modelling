# Transport Demand Modelling Investigation
by Theodore Colbert

## Description
The [National Transport Model (NTM)](https://www.gov.uk/government/collections/transport-appraisal-and-modelling-tools) provides an extensive forecast of the demand for different modes of transport across the country, up to 2051. However, there are not any publicly available tools that can be used to analyse the performance of existing infrastructure and public transport networks in meeting this demand. Therefore, to inviestigate this possibility, I propose designing an automated system that will use the NTM to calculate the demand for rail journeys in a given region, and allocate this demand to the existing stations and tracks. We will consider travel times to and from stations and along tracks to highlight journeys taking longer than they should be, and locate the best areas for new stations, rail lines or track upgrades that access potential passengers previously put off by slow journeys on the existing network.

## Installation

### Python

To run the demand modelling program you will need Python 3 installed. Then run the following commands:
```
pip3 install pandas
pip3 install pyshp
```

### Data Generation

The trip-end data is sourced from the [National Transport Model](https://www.gov.uk/government/collections/transport-appraisal-and-modelling-tools) and can be generated using [TEMPro](https://www.gov.uk/government/publications/tempro-downloads).

### Visualisation

We can use [QGIS](https://qgis.org/) to view the [NTEM zones](https://www.data.gov.uk/dataset/9a7501fb-4524-4171-ab9c-fc431eae538e/visual-boundaries-for-the-national-trip-end-model-ntem) on a map, sourced from [OpenStreetMap](https://wiki.openstreetmap.org/wiki/Main_Page).

## Usage

To run the current demand modelling program prototype, open a terminal at the root directory and run the following:
```
python3 tdm.py
```
At this stage, we are just printing the parsed data values to observe what data is available.

