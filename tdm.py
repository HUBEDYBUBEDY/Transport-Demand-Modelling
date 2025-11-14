import pandas as pd
import shapefile as shp

import geopandas as gpd
from pyproj import CRS
from shapely.geometry import Point

import time

# Obtained from the .dbf file for NTEM zones
SHP_FIELD_NAMES = ['Zone_ID', 'Zone_Code', 'Zone_Name', 'Local_Auth', 'Region']

# More readable, relevant form to describe zones
ZONE_AXIS = 'Code'
ZONE_INFO_COLUMNS = ['ID', 'Name', 'Local Authority', 'Region', 'Type', 'Centre', 'BBox Area']

# All region codes for Great Britain
REGIONS = ['EAST', 'EM', 'GB', 'LON', 'NE', 'NW', 'SCOTLAND', 'SE', 'SW', 'WALES', 'WM', 'YH']

# List of Local Authorities to include in each zone type
ZONE_TYPE_TO_LOCAL_AUTHS = {
  4: [
    'Sheffield',
    'Leeds',
    'Newcastle upon Tyne',
    'Glasgow City'
  ],
  5: [
    'Liverpool',
    'Manchester',
    'Birmingham'
  ],
  6: [
    'Barnsley',
    'Doncaster',
    'Leeds',
    'Bradford',
    'Rotherham',
    'Sheffield',
    'Gateshead',
    'Newcastle upon Tyne',
    'Wakefield',
    'Kirklees',
    'Calderdale',
    'Sunderland',
    'South Tyneside',
    'North Tyneside'
  ],
  7: [
    'Liverpool',
    'Bolton',
    'Bury',
    'Manchester',
    'Oldham',
    'Rochdale',
    'Salford',
    'Stockport',
    'Birmingham',
    'Solihull',
    'Walsall',
    'Wolverhampton',
    'Wigan',
    'Tameside',
    'Trafford',
    'Knowsley',
    'St. Helens',
    'Sefton',
    'Wirral',
    'Coventry',
    'Dudley',
    'Sandwell'
  ],
  8: [
    'Leicester',
    'Nottingham',
    'Kingston upon Hull, City of',
    'Middlesbrough',
    'City of Edinburgh'
  ],
  9: [
    'Blackpool',
    'Preston',
    # 'Ellesmere Port', cannot include (within 'Cheshire West and Chester')
    'Stoke-on-Trent',
  ],
  10: [
    'Plymouth',
    'Swansea',
    'Cardiff',
    'Bristol, City of',
    'Bournemouth',
    'Southampton',
    'Portsmouth',
    'Brighton and Hove',
    'Reading',
    'Southend-on-Sea'
  ],
  12: [
    'Aberdeen City',
    'Dundee City',
    'York',
    'North East Lincolnshire', # Contains Grimsby
    'Lincoln',
    'Mansfield',
    'Chesterfield',
    'Derby',
    'Northampton'
  ],
  13: [
    'Telford and Wrekin',
    'Nuneaton and Bedworth',
    'Warrington',
    # 'Wigan', cannot include because more is part of Greater Manchester
    'Blackburn with Darwen',
    'Burnley'
  ],
  14: [
    'Norwich',
    'Peterborough',
    'Cambridge',
    'Bedford',
    'Milton Keynes',
    'Ipswich',
    'Colchester',
    'Basildon',
    'Oxford',
    'Swindon',
    'Slough',
    'Luton',
    'Wycombe',
    'Thanet', # Contains Margate
    'Medway',
    'Crawley',
    'Rushmoor', # Contains Farnborough
    'Cheltenham',
    'Gloucester',
    'Newport',
    'Torbay', # Contains Torquay
    'Exeter',
    'Eastbourne', # Included from map
    'Hastings' # Included from map
  ]
}

# Rural Urban Code to description
RUC11CD_TO_RUC11 = {
  'A1': 'Urban major conurbation',
  'B1': 'Urban minor conurbation',
  'C1': 'Urban city and town',
  'C2': 'Urban city and town in a sparse setting',
  'D1': 'Rural town and fringe',
  'D2': 'Rural town and fringe in a sparse setting',
  'E1': 'Rural village and dispersed',
  'E2': 'Rural village and dispersed in a sparse setting'
}

# Bounding Box area threshold for urban zone type (16)
URBAN_AREA_THRESHOLD = 18000000

class Coord:
  def __init__(self, lat, long):
    self.lat = lat
    self.long = long

  def __repr__(self):
    return f"({self.lat}, {self.long})"


class Zone:
  def __init__(self, record, shape):
    self.id = record[0]
    self.code = record[1]
    self.name = record[2]
    self.local_auth = record[3]
    self.region = record[4]
    self.type = 0

    self.shape = shape
    self.centre = self.get_centre()
    self.area = self.get_area()

  def get_centre(self):
    # Calculate area using Shoelace formula

    area = 0
    coord_diff = []

    for i in range(len(self.shape.points)):
      if (i == len(self.shape.points)-1):
        next_i = 0
      else:
        next_i = i+1

      coord_diff.append(self.shape.points[i][0] * self.shape.points[next_i][1] - self.shape.points[next_i][0] * self.shape.points[i][1])
      area += coord_diff[i]

    area /= 2

    # Calculate centre using Centroid formula

    lat = 0
    long = 0

    for i in range(len(self.shape.points)):
      if (i == len(self.shape.points)-1):
        next_i = 0
      else:
        next_i = i+1

      lat += (self.shape.points[i][0] + self.shape.points[next_i][0]) * coord_diff[i]
      long += (self.shape.points[i][1] + self.shape.points[next_i][1]) * coord_diff[i]

    lat /= 6 * area
    long /= 6 * area

    return Coord(lat, long)

  def get_area(self):
    bbox = self.shape.bbox

    return abs((bbox[2]-bbox[0]) * (bbox[3]-bbox[1]))

  def to_array(self):
    return [self.id, self.name, self.local_auth, self.region, self.type, self.centre, self.area]

  def __repr__(self):
    return f"{self.code}: {self.to_array()}"


def parse_trip_end_csv(csv_file):
  # Read trip-end data from input csv
  te_df = pd.read_csv(f"{csv_file}.csv", header=2)

  # The exported format is always the same
  # so we can use specific indexes/labels to locate relevant data

  # Select relevant scenario
  start_index = te_df.index[te_df['Level'] == 'Scenario 1 (Regional)'].tolist()[0]
  end_index = te_df.index[te_df['Level'] == 'Scenario 2 (Regional)'].tolist()[0]

  te_df = te_df.drop(te_df.index[end_index-1:])
  te_df = te_df.drop(te_df.index[:start_index+3])

  # Filter to NTEM zone level
  EXCLUDED_LEVELS = ['GB', 'Region', 'County', 'Authority']
  te_df = te_df[~te_df['Level'].isin(EXCLUDED_LEVELS)]

  # Format with more relevant columns/index
  te_df = te_df.rename(columns={'Level':ZONE_AXIS})
  te_df = te_df.drop(columns='Name')
  te_df = te_df.set_index(ZONE_AXIS)

  # Save to csv
  te_df.to_csv(f"{csv_file}_parsed.csv")

  return te_df


def parse_zone_shapefile(region):
  # Read the corresponding zone shapefile for the given region
  zone_sf = shp.Reader(f"shapefiles/zones/{region}_70_region.shp")
  centre_sf_filename = f"shapefiles/centroids/{region}_centre.shp"
  zone_info_filename = f"zone_data/{region}_info.csv"

  print(f"There are {len(zone_sf.shapes())} zones in {region}")

  print("\nCalculating centres/area...")
  start = time.process_time()

  # Prepare a new shapefile to store the zone centres
  zones = []
  zone_codes = []
  centre_sf = shp.Writer(centre_sf_filename)
  centre_sf.field('Zone_Code', 'C')

  # Iterate through zone shapefiles, retrieve info and calculate centres
  for i in range(len(zone_sf.shapes())):
    zone = Zone(zone_sf.record(i), zone_sf.shape(i))
    zones.append(zone.to_array())
    zone_codes.append(zone.code)

    centre_sf.point(zone.centre.lat, zone.centre.long)
    centre_sf.record(zone.code)

  zone_sf.close()
  centre_sf.close()

  end = time.process_time()
  print(f"Completed in: {end - start}s")
  print(f"Written to {centre_sf_filename}")

  print("\nCreating dataframe...")
  start = time.process_time()

  # Prepare dataframe with zone info and centres then save to a csv
  zone_info = pd.DataFrame(data=zones, columns=ZONE_INFO_COLUMNS, index=zone_codes)
  zone_info = zone_info.rename_axis(ZONE_AXIS)
  zone_info.to_csv(zone_info_filename)

  end = time.process_time()
  print(f"Completed in: {end - start}s")
  print(f"Written to {zone_info_filename}")

  return zone_info


def get_local_auth(geography):
  geography_split = geography.split(" - ")

  if ("BUASD" in geography):
    return geography_split[1].replace(" BUASD", "")
  else:
    return geography.replace(" BUA", "")
  

def get_conurbation(geography):
  geography_split = geography.split(" - ")

  if ("BUASD" in geography):
    return geography_split[0]
  else:
    return ""


def parse_census_csv(csv_file):
  # Read census data from input csv
  census_df = pd.read_csv(f"{csv_file}.csv")

  # Parse geography to get local authority and conurbation
  census_df['Local Authority'] = census_df['geography'].map(get_local_auth)
  census_df['Conurbation'] = census_df['geography'].map(get_conurbation)

  # Remove uneeded columns and reorder for readability
  EXCLUDED_COLUMNS = ["date", "geography", "geography code", "Rural Urban", "Males", "Females", "Lives in a household", "Lives in a communal establishment", "Schoolchild or full-time student aged 4 and over at their non term-time address", "Area (Hectares)", "Density (number of persons per hectare)"]
  census_df = census_df.drop(columns=EXCLUDED_COLUMNS)
  census_df = census_df[['Local Authority', 'Conurbation', 'Population']]

  # Save to csv
  census_df.to_csv(f"{csv_file}_parsed.csv")

  return census_df


# Read in existing info from file
def get_zone_info(region):
  zone_info_filename = f"zone_data/{region}_info.csv"
  return pd.read_csv(zone_info_filename)


# Get zone info with centroids
def get_zone_info_with_centroids(region):
  # Read info from existing file, drop existing RUC columns
  zone_info = get_zone_info(region)
  zone_info = zone_info.drop(columns=['x','y'], errors='ignore')

  # Read centroid data from input csv
  centroid_df = pd.read_csv(f"MSOA_centroids_england_wales.csv")

  # Remove unwanted columns, just keep x and y
  EXCLUDED_COLUMNS = ["OBJECTID", "MSOA11NM", "GlobalID"]
  centroid_df = centroid_df.drop(columns=EXCLUDED_COLUMNS)
  centroid_df = centroid_df.rename(columns={'MSOA11CD':ZONE_AXIS})
  centroid_df = centroid_df.set_index(ZONE_AXIS)

  # Add centroid to zone info
  zone_info = pd.merge(zone_info, centroid_df, on=ZONE_AXIS, how='left')

  # Reset index and save to file
  zone_info = zone_info.set_index(ZONE_AXIS)
  zone_info.to_csv(f'zone_data/{region}_info.csv')

  return zone_info


# Get zone info with Rural Urban Codes
def get_zone_info_with_RUC(region):
  # Read info from existing file, drop existing RUC columns
  zone_info = get_zone_info(region)
  zone_info = zone_info.drop(columns=['RUC11CD', 'RUC11'], errors='ignore')

  # Read 'Rural Urban' data for england and wales zone codes
  ruc_df = pd.read_csv("zone_data/zone_types/MSOA_RUC_england_wales_2011.csv")

  # Remove unwanted columns, keep just RUC11CD and RUC11
  ruc_df = ruc_df.drop(columns=['FID','MSOA11NM'])
  ruc_df = ruc_df.rename(columns={'MSOA11CD':ZONE_AXIS})
  ruc_df = ruc_df.set_index(ZONE_AXIS)

  # Add Rural Urban Codes to zone info
  zone_info = pd.merge(zone_info, ruc_df, on=ZONE_AXIS, how='left')

  # Reset index and save to file
  zone_info = zone_info.set_index(ZONE_AXIS)
  zone_info.to_csv(f'zone_data/{region}_info.csv')

  return zone_info


# Get zone info with population
def get_zone_info_with_population(region):
  # Read info from existing file, drop existing population columns
  zone_info = get_zone_info(region)
  zone_info = zone_info.drop(columns=['Population', 'Population Density (per hectare)'], errors='ignore')

  # Read population data for england and wales
  pop_df = pd.read_csv("zone_data/zone_types/MSOA_population_england_wales_2011.csv")

  # Remove unwanted columns, keep just population and density
  EXCLUDED_COLUMNS = ["date", "geography", "Rural Urban", "Males", "Females", "Lives in a household", "Lives in a communal establishment", "Schoolchild or full-time student aged 4 and over at their non term-time address", "Area (Hectares)"]
  pop_df = pop_df.drop(columns=EXCLUDED_COLUMNS)
  pop_df = pop_df.rename(columns={'geography code':ZONE_AXIS, 'Density (number of persons per hectare)':'Population Density (per hectare)'})
  pop_df = pop_df.set_index(ZONE_AXIS)

  # Add population data to zone info
  zone_info = pd.merge(zone_info, pop_df, on=ZONE_AXIS, how='left')

  # Reset index and save to file
  zone_info = zone_info.set_index(ZONE_AXIS)
  zone_info.to_csv(f'zone_data/{region}_info.csv')

  return zone_info


# Get zone info with types of each zone 1-17
def get_zone_info_with_types(region):
  zone_info = get_zone_info(region)

  # Define conditions from known info to determine zone type
  conurbation_only_RUC = zone_info['RUC11CD'].isin(['A1', 'B1'])
  urban_RUC = zone_info['RUC11CD'].isin(['A1', 'B1', 'C1'])
  urban_area = zone_info['BBox Area'] <= URBAN_AREA_THRESHOLD
  scottish = zone_info[ZONE_AXIS].str.contains('S')

  # 2-3: Parse london inner/outer boroughs for unique local authorities
  london_zone_types = pd.read_csv("zone_data/zone_types/london_inner_outer.csv")
  inner_london = london_zone_types[london_zone_types['Location'] == 'Inner']['Local Authority'].unique()
  outer_london = london_zone_types[london_zone_types['Location'] == 'Outer']['Local Authority'].unique()

  # 4-7: Use given list of cities (and area census) to get local authorites for each city and its' conurbation
  ne_central_conurbation = ZONE_TYPE_TO_LOCAL_AUTHS[4]
  w_central_conurbation = ZONE_TYPE_TO_LOCAL_AUTHS[5]
  ne_conurbation_surrounds = ZONE_TYPE_TO_LOCAL_AUTHS[6]
  w_conurbation_surrounds = ZONE_TYPE_TO_LOCAL_AUTHS[7]

  # 8-10: Use given list of local authorities, if name does not match use the existing authority that contains it
  ne_urban_big = ZONE_TYPE_TO_LOCAL_AUTHS[8]
  w_urban_big = ZONE_TYPE_TO_LOCAL_AUTHS[9]
  s_urban_big = ZONE_TYPE_TO_LOCAL_AUTHS[10]

  # 12-14: Use given list of local authorities, if name does not match use the existing authority that contains it
  ne_urban_large = ZONE_TYPE_TO_LOCAL_AUTHS[12]
  w_urban_large = ZONE_TYPE_TO_LOCAL_AUTHS[13]
  s_urban_large = ZONE_TYPE_TO_LOCAL_AUTHS[14]

  # 16-17: Use Rural Urban Classifications and Bounding Box Area only for remaining zones
  zone_info = zone_info.assign(Type=17)
  zone_info.loc[(urban_RUC | scottish) & urban_area, 'Type'] = 16

  # Set zone types for given local authorities
  zone_info.loc[zone_info['Local Authority'].isin(inner_london), 'Type'] = 2
  zone_info.loc[zone_info['Local Authority'].isin(outer_london), 'Type'] = 3

  zone_info.loc[zone_info['Local Authority'].isin(ne_conurbation_surrounds), 'Type'] = 6
  zone_info.loc[zone_info['Local Authority'].isin(w_conurbation_surrounds), 'Type'] = 7
  zone_info.loc[(zone_info['Local Authority'].isin(ne_central_conurbation)) & (conurbation_only_RUC | scottish), 'Type'] = 4
  zone_info.loc[(zone_info['Local Authority'].isin(w_central_conurbation)) & (conurbation_only_RUC), 'Type'] = 5

  zone_info.loc[(zone_info['Local Authority'].isin(ne_urban_big)) & (urban_RUC | scottish), 'Type'] = 8
  zone_info.loc[(zone_info['Local Authority'].isin(w_urban_big)) & (urban_RUC), 'Type'] = 9
  zone_info.loc[(zone_info['Local Authority'].isin(s_urban_big)) & (urban_RUC), 'Type'] = 10

  zone_info.loc[(zone_info['Local Authority'].isin(ne_urban_large)) & (urban_RUC | scottish), 'Type'] = 12
  zone_info.loc[(zone_info['Local Authority'].isin(w_urban_large)) & (urban_RUC), 'Type'] = 13
  zone_info.loc[(zone_info['Local Authority'].isin(s_urban_large)) & (urban_RUC), 'Type'] = 14

  # Reset index and save to file
  zone_info = zone_info.set_index(ZONE_AXIS)
  zone_info.to_csv(f'zone_data/{region}_info.csv')

  return zone_info


def write_types_to_shapefile(region, info):
  # Read existing shapefile for region
  zone_sf_r = shp.Reader(f"shapefiles/zones/{region}_70_region.shp")
  zone_sf_w = shp.Writer(f"shapefiles/zones/{region}_70_region_with_types.shp")

  # Set fields to existing
  zone_sf_w.fields = list(zone_sf_r.fields)

  # Add new Type field
  zone_sf_w.field("Type", "N")

  # For each shape...
  for shaperec in zone_sf_r.iterShapeRecords():
    # Add type to existing record
    zone_rec = shaperec.record
    zone_type = info._get_value(zone_rec[1], 'Type')
    zone_rec.append(zone_type)

    # Save shape with new record
    zone_sf_w.record(*zone_rec)
    zone_sf_w.shape(shaperec.shape)

  zone_sf_r.close()
  zone_sf_w.close()


def main():
  # pd.set_option('display.max_rows', None)

  # print(parse_trip_end_csv("trip_end_data/gb_rail_2025"))

  # 1 - Parse zone shapefile and create zone_info
  # print(parse_zone_shapefile('GB'))

  # 2 - Add census data to zone_info
  # print(get_zone_info_with_RUC('GB'))
  # print(get_zone_info_with_population('GB'))

  # 3 - Calculate types
  # zone_info_with_types = get_zone_info_with_types('GB')
  # write_types_to_shapefile('GB', zone_info_with_types)


if __name__ == "__main__":
  main()