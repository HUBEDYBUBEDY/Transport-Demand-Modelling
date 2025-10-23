import pandas as pd
import shapefile as shp

import geopandas as gpd
from pyproj import CRS
from shapely.geometry import Point

import time

# Obtained from the .dbf file for NTEM zones
SHP_FIELD_NAMES = ['Zone_ID', 'Zone_Code', 'Zone_Name', 'Local_Auth', 'Region']

# More readable, relevant form to describe zones
ZONE_AXIS = 'Zone'
ZONE_INFO_COLUMNS = ['ID', 'Name', 'Local Authority', 'Region', 'Centre']

# All region codes for Great Britain
REGIONS = ['EAST', 'EM', 'GB', 'LON', 'NE', 'NW', 'SCOTLAND', 'SE', 'SW', 'WALES', 'WM', 'YH']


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

    self.shape = shape
    self.centre = self.get_centre()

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

  def to_array(self):
    return [self.id, self.name, self.local_auth, self.region, self.centre]

  def __repr__(self):
    return f"{self.code}: {self.to_array()}"


def parse_csv(csv_file):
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
  te_df = te_df.rename(columns={"Level": ZONE_AXIS})
  te_df = te_df.drop(columns='Name')
  te_df = te_df.set_index(ZONE_AXIS)

  # Save to csv
  te_df.to_csv(f"{csv_file}_parsed.csv")

  return te_df

def parse_zone_shapefile(region):
  # Read the corresponding zone shapefile for the given region
  zone_sf = shp.Reader(f"zone_shapefiles/{region}_70_region.shp")
  centre_sf_filename = f"zone_centre_shapefiles/{region}_centre.shp"
  zone_info_filename = f"zone_data/{region}_info.csv"

  print(f"There are {len(zone_sf.shapes())} zones in {region}")

  print("\nCalculating centres...")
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


def main():
  # print(parse_csv("trip_end_data/gm_rail_2025"))

  print(parse_zone_shapefile('NW'))

  # print("Calculating distances...")

  # bolton001 = zones["E02000984"].centre
  # bolton002 = zones["E02000985"].centre

  # print(bolton001, bolton002)

  # crs_27700 = CRS.from_epsg(27700)

  # bolton001DF = gpd.GeoDataFrame([[Point(bolton001.lat, bolton001.long)]], geometry='geometry', crs=crs, columns=['geometry'])
  
  # # bolton002 = 

  # # Define the projection with bolton001 at centre and all other coordinates at proportionally correct distance
  # aeqd = CRS(proj='aeqd', ellps='WGS84', datum='WGS84', lat_0=bolton001.lat, lon_0=bolton001.long).srs
  # bolton001DF = bolton001DF.to_crs(crs=aeqd)
  # print(bolton001DF)
  # print(bolton001DF.crs)


if __name__ == "__main__":
  main()