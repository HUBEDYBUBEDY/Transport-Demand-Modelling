import pandas as pd
import shapefile as shp
import time

from shared import Coord, Region, Code
from trip_end import TRIP_END_PATH, parse_entry_exit_csv
from zone_info import ZONE_AXIS, get_centred_zone_list
from calibration import CALIBRATION_PATH, RESULTS_PATH, read_total_trips_I_J

STATION_MODEL_PATH = "model_data/stations/"

STATION_INFO_COLUMNS = ['Name', 'Entry/Exits', 'Interchanges', 'Region', 'Owner', 'x', 'y']
STATION_DISTANCE_COLUMNS = ['TLC', 'Distance']

TLC = str

class StationBase:
  def __init__(self, tlc: TLC):
    self.tlc = tlc

  def __repr__(self):
    return f"{self.code}"

class StationCentred(StationBase):
  def __init__(self, tlc: TLC, centre: Coord):
    StationBase.__init__(self, tlc)
    self.centre = centre

  def __repr__(self):
    return f"{self.tlc}: {self.centre}"

class StationGeographic(StationCentred):
  def __init__(self, data_row, coords):
      StationCentred.__init__(self, data_row['TLC'], Coord(coords[0], coords[1]))

      self.name = data_row['Station name']
      self.entry_exits = data_row['All tickets']    if(data_row['All tickets'] != '[z]') else 0
      self.interchanges = data_row['Interchanges']  if(data_row['Interchanges'] != '[z]') else 0
      self.region = data_row['Region']
      self.owner = data_row['Owner']

  def to_array(self):
    return [self.name, self.entry_exits, self.interchanges, self.region, self.owner, self.centre.x, self.centre.y]

  def __repr__(self):
    return f"{self.tlc}: {self.to_array()}"

def parse_station_shapefile() -> pd.DataFrame:
  """Parse station shapefiles to generate combined info using ORR data"""

  station_sf = shp.Reader(f"shapefiles/stations/uk_stations_parsed.shp")
  station_info_sf = shp.Writer(f"shapefiles/stations/uk_stations_info.shp")
  station_df = pd.read_csv(f"{TRIP_END_PATH}station/station_entry_exit_2025_parsed.csv")
  station_info_filename = f"{TRIP_END_PATH}station/station_info.csv"

  print(f"There are {len(station_sf.shapes())} stations in shapefile")

  # Prepare a new shapefile to store simple station info
  stations = []
  TLCs = []
  station_info_sf.field('tlc', 'C')
  station_info_sf.field('name', 'C')
  station_info_sf.field('entry_exits', 'N')
  station_info_sf.field('interchanges', 'N')
  station_info_sf.field('region', 'C')
  station_info_sf.field('owner', 'C')

  # Iterate through station shapefiles, retrieve coordinates, add entry/exit info if recognised
  for i in range(len(station_sf.shapes())):
    TLC = station_sf.record(i)['ref__crs']
    row_index = station_df.index[station_df['TLC'] == TLC].tolist()

    if(len(row_index) > 0):
      row = station_df.iloc[row_index[0]]
      station = StationGeographic(row, station_sf.shape(i).points[0])
      stations.append(station.to_array())
      TLCs.append(station.tlc)

      # print(station)
      station_info_sf.point(station.centre.x, station.centre.y)
      station_info_sf.record(station.tlc, station.name, station.entry_exits, station.interchanges, station.region, station.owner)

  station_sf.close()
  station_info_sf.close()

  print(f"Successfully recognised and processed {len(TLCs)} stations from entry/exit data")

  # Prepare dataframe with station info and coordinates, then save to csv
  station_info = pd.DataFrame(data=stations, columns=STATION_INFO_COLUMNS, index=TLCs)
  station_info = station_info.rename_axis('TLC')
  station_info.to_csv(station_info_filename)

  return station_info

def get_station_info() -> pd.DataFrame:
  """Read in existing info from file"""

  return pd.read_csv(f"{TRIP_END_PATH}station/station_info.csv", index_col=0)

def get_station_list() -> list[StationCentred]:
  """Get list of centred stations from info"""

  station_info = get_station_info()
  stations = []

  for r in station_info.itertuples():
    stations.append(StationCentred(r.Index, Coord(r.x, r.y)))

  return stations

def generate_nearest_stations_to_zones(region: Region) -> dict:
  """Generate csv map of zones to nearest station"""

  centred_zones = get_centred_zone_list(region)
  stations = get_station_list()
  zones_to_station = {}

  for zone in centred_zones:
    nearest_station = stations[0]
    nearest_distance = zone.centre.distance_to(nearest_station.centre)
    nearest_station = nearest_station.tlc

    for station in stations:
      distance = zone.centre.distance_to(station.centre)
      if (distance < nearest_distance):
        nearest_station = station.tlc
        nearest_distance = distance

    zones_to_station[zone.code] = (nearest_station, nearest_distance)

  zones_to_station_df = pd.DataFrame.from_dict(zones_to_station, orient='index')
  zones_to_station_df.index.name = ZONE_AXIS
  zones_to_station_df.columns = STATION_DISTANCE_COLUMNS
  zones_to_station_df.to_csv(f"{STATION_MODEL_PATH}{region}_nearest_stations.csv")

  return zones_to_station

def get_nearest_stations_to_zones(region: Region) -> dict[Code, TLC]:
  """Read csv map of zones to nearest station, convert to dict"""

  zones_to_station_df = pd.read_csv(f"{STATION_MODEL_PATH}{region}_nearest_stations.csv", index_col=0)
  zones_to_station_df = zones_to_station_df.drop(columns={'Distance'})
  zones_to_station_dict = zones_to_station_df.to_dict()['TLC']

  return zones_to_station_dict

def draw_zone_to_station(region: Region):
  """Read csv info for zones/station, draw lines between nearest station to each zone, save to shapefile"""

  # Prepare a new shapefile to store simple station info
  zone_station_paths_sf = shp.Writer(f"shapefiles/stations/zone_station_paths.shp")
  zone_station_paths_sf.field('zone', 'C')
  zone_station_paths_sf.field('station', 'C')
  zone_station_paths_sf.field('station_region', 'C')

  zones_centred = get_centred_zone_list(region)
  station_info = get_station_info()
  zones_to_stations = get_nearest_stations_to_zones(region)

  for zone in zones_centred:
    tlc = zones_to_stations[str(zone.code)]
    station_row = station_info.loc[tlc]
    # print(station_row)
    station_coords = Coord(station_row['x'], station_row['y'])
    print(zone.centre, station_coords)

    zone_station_paths_sf.line([[[zone.centre.x, zone.centre.y], [station_coords.x, station_coords.y]]])
    zone_station_paths_sf.record(zone.code, tlc, station_row['Region'])

  zone_station_paths_sf.close()

def assign_trips_to_stations(test: str, region: Region) -> dict[TLC, float]:
  """Read trips csv and assign to nearest station"""

  print(f"Reading {test} trip matrix csv for {region}...")
  start_time = time.time()

  total_trips_df = read_total_trips_I_J(test)
  total_trips_dict = total_trips_df.to_dict()
  nearest_stations = get_nearest_stations_to_zones(region)

  end_time = time.time()
  print(f"Completed in {end_time-start_time}")

  print(f"Assigning to stations...")
  start_time = time.time()

  model_entry_exits = {station: 0 for station in nearest_stations.values()}

  for origin, trip_pairs in total_trips_dict.items():
    for destination, trips in trip_pairs.items():
      # Convert from daily to yearly trips
      trips *= 365

      # For each trip between origin/destination pair:
      # 1. add entries to origin station
      model_entry_exits[nearest_stations[origin]] += trips

      # 2. add exits to destination station
      model_entry_exits[nearest_stations[destination]] += trips

  end_time = time.time()
  print(f"Completed in {end_time-start_time}")

  return model_entry_exits

def compare_model_trips_to_entry_exit(test: str, region: Region) -> pd.DataFrame:
  """Calculate absolute/percentage difference with each station and return"""

  print(f"Calculating difference between actual/model entry/exits per station in {test}...")

  model_entry_exits_dict = assign_trips_to_stations(test, region)
  station_info = get_station_info()
  differences = {station: {} for station in model_entry_exits_dict.keys()}

  for station, model_entry_exits in model_entry_exits_dict.items():
    actual_entry_exits = station_info.loc[station]['Entry/Exits']
    diff = model_entry_exits - actual_entry_exits
    if (actual_entry_exits != 0):
      percentage_diff = round((diff/actual_entry_exits) * 100, 5)
    else:
      diff = 0
      percentage_diff = 0
    differences[station] = {'Actual': actual_entry_exits, 'Model': model_entry_exits, 'Difference': diff, 'Percentage Difference': percentage_diff}

  differences_df = pd.DataFrame.from_dict(differences, orient='index')
  differences_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/station_assignment/{test}_station_diff.csv")
  print(f"Total actual entry/exits vs model: {differences_df.loc[:, 'Actual'].sum()} vs {round(differences_df.loc[:, 'Model'].sum(), 1)}")
  print(f"Total difference: {round(differences_df.loc[:, 'Difference'].sum(),1)} = {round(differences_df.loc[:, 'Percentage Difference'].mean(), 5)}%")

  return differences_df

def create_model_entry_exits_shapefile(test: str) -> pd.DataFrame:
  """Parse souce station shapefile, create new shapefile with model data"""

  print(f"Writing {test} results to shapefile...")

  source_sf = shp.Reader(f"shapefiles/stations/uk_stations_info.shp")
  output_sf = shp.Writer(f"shapefiles/stations/stations_{test}.shp")
  differences_df = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/station_assignment/{test}_station_diff.csv", index_col=0)

  # Prepare new shapefile to store station info with model data
  output_sf.fields = list(source_sf.fields)
  output_sf.field('model_entry_exits', 'N')
  output_sf.field('diff', 'N')
  output_sf.field('percent_diff', 'N')

  for shape_rec in source_sf.iterShapeRecords():
    station_rec = shape_rec.record
    tlc = station_rec[0]

    # Add model data to existing record
    if tlc in differences_df.index:
      model_entry_exits = differences_df._get_value(tlc, 'Model')
      diff = differences_df._get_value(tlc, 'Difference')
      percent_diff = differences_df._get_value(tlc, 'Percentage Difference')
      station_rec.append(model_entry_exits)
      station_rec.append(diff)
      station_rec.append(percent_diff)

    # Save shape with new record
    output_sf.record(*station_rec)
    output_sf.shape(shape_rec.shape)

  source_sf.close()
  output_sf.close()

def main():
  test = "gb_rail_2015_after_opt_multi"
  region = 'GB'

  # parse_station_shapefile()
  # print(get_station_info())
  # print(get_station_list())
  # generate_nearest_stations_to_zones('NW')
  # print(get_nearest_stations_to_zones('NW'))
  # draw_zone_to_station('GB')

  compare_model_trips_to_entry_exit(test, region)
  create_model_entry_exits_shapefile(test)

if __name__ == "__main__":
  main()