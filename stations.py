import pandas as pd
import shapefile as shp
import time

from shared import Coord, Region, Code, ZoneCentred
from trip_end import TRIP_END_PATH, parse_entry_exit_csv
from zone_info import ZONE_AXIS, get_centred_zone_list
from calibration import CALIBRATION_PATH, RESULTS_PATH, read_total_trips_I_J

STATION_MODEL_PATH = "model_data/stations/"

STATION_INFO_COLUMNS = ['Name', 'Entry_Exits', 'Interchanges', 'Region', 'Owner', 'x', 'y']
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

class StationEntryExit(StationCentred):
  def __init__(self, tlc: TLC, centre: Coord, entry_exits: int):
    StationCentred.__init__(self, tlc, centre)
    self.entry_exits = entry_exits

  def __repr__(self):
    return f"{self.tlc}: {self.centre}, {self.entry_exits}"

class StationEntryExitDistance(StationEntryExit):
  def __init__(self, station: StationEntryExit, distance):
    StationEntryExit.__init__(self, station.tlc, station.centre, station.entry_exits)
    self.distance = distance

  def __repr__(self):
    return f"{self.tlc}: {self.centre}, {self.entry_exits} at {self.distance}m"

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

def get_station_centred_list() -> list[StationCentred]:
  """Get list of centred stations from info"""

  station_info = get_station_info()
  stations = []

  for r in station_info.itertuples():
    stations.append(StationCentred(r.Index, Coord(r.x, r.y)))

  return stations

def get_station_entry_exit_list() -> list[StationEntryExit]:
  """Get list of centred stations from info"""

  station_info = get_station_info()
  stations = []

  for r in station_info.itertuples():
    stations.append(StationEntryExit(r.Index, Coord(r.x, r.y), r.Entry_Exits))

  return stations

def generate_nearest_stations_to_zones(region: Region) -> dict:
  """Generate csv map of zones to nearest station"""

  centred_zones = get_centred_zone_list(region)
  stations = get_station_centred_list()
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

def get_nearest_n_stations_to_zone(zone: ZoneCentred, stations: list[StationEntryExit], n: int, d: int) -> tuple[list[StationEntryExitDistance], int]:
  RURAL_D = 50000
  nearest_stations: list[StationEntryExitDistance] = []

  # Fill with up to n stations within threshold from start of station list
  for i in range(len(stations)):
    station = stations[i]
    distance = zone.centre.distance_to(station.centre)

    if distance < d and len(nearest_stations) < n:
      nearest_stations.append(StationEntryExitDistance(station, distance))
    elif len(nearest_stations) >= n:
      break

  # There are at least n stations within threshold, check if any remaining stations are closer
  if len(nearest_stations) >= n:
    for i in range(i, len(stations)):
      station = stations[i]
      distance = zone.centre.distance_to(station.centre)

      if distance < d:
        for j in range(len(nearest_stations)):
          nearest_distance = nearest_stations[j].distance

          if distance < nearest_distance:
            nearest_stations[j] = StationEntryExitDistance(station, distance)
            break
  # If there are no stations within threshold, use rural threshold to ensure all stations have allocated entry/exits
  elif len(nearest_stations) == 0:
    for station in stations:
      distance = zone.centre.distance_to(station.centre)

      if distance < RURAL_D:
        nearest_stations.append(StationEntryExitDistance(station, distance))

  # Get sum of entry/exits over nearest stations for each zone
  total_entry_exits = 0
  for station in nearest_stations:
    total_entry_exits += station.entry_exits

  return (nearest_stations, total_entry_exits)

def weighted_assign_trips_to_stations(test: str, region: Region, n: int, d: int)  -> dict[TLC, float]:
  print(f"Reading {test} trip matrix csv for {region}...")
  start_time = time.time()

  total_trips_df = read_total_trips_I_J(test)
  total_trips_dict = total_trips_df.to_dict()
  zones = get_centred_zone_list(region)
  stations = get_station_entry_exit_list()

  end_time = time.time()
  print(f"Completed in {end_time-start_time}")

  # Calculate nearest n stations within threshold for each zone
  nearest_n_stations_to_zones: dict[Code, tuple[list[StationEntryExitDistance], int]] = {}
  for zone in zones:
    nearest_n_stations_to_zones[zone.code] = get_nearest_n_stations_to_zone(zone, stations, n, d)

  print(f"Assigning to stations using n={n}, d={d}...")
  start_time = time.time()

  model_entry_exits: dict[TLC, float] = {station.tlc: 0 for station in stations}

  for origin, trip_pairs in total_trips_dict.items():
    for destination, trips in trip_pairs.items():
      # Convert from daily to yearly trips
      trips *= 365

      # For each set of trips between origin/destination pair:
      # 1. add entries to nearest n origin stations, weighted by actual entry/exits
      nearest_n_stations_to_destination, total_entry_exits = nearest_n_stations_to_zones[origin]
      for station in nearest_n_stations_to_destination:
        model_entry_exits[station.tlc] += trips * (station.entry_exits/total_entry_exits)

      # 1. add exits to nearest n destination stations, weighted by actual entry/exits
      nearest_n_stations_to_destination, total_entry_exits = nearest_n_stations_to_zones[destination]
      for station in nearest_n_stations_to_destination:
        model_entry_exits[station.tlc] += trips * (station.entry_exits/total_entry_exits)

  end_time = time.time()
  print(f"Completed in {end_time-start_time}")

  return model_entry_exits

def compare_model_trips_to_entry_exit(test: str, region: Region, weighted: bool = False, n: int = 5, d: float = 5000) -> pd.DataFrame:
  """Calculate absolute/percentage difference with each station and return"""

  if (weighted == True):
    print(f"Calculating weighted difference between actual/model entry/exits per station in {test}...")
    diff_name = f"{test}_station_weighted_diff.csv"
    model_entry_exits_dict = weighted_assign_trips_to_stations(test, region, n, d)
  else:
    print(f"Calculating difference between actual/model entry/exits per station in {test}...")
    diff_name = f"{test}_station_diff.csv"
    model_entry_exits_dict = assign_trips_to_stations(test, region)

  station_info = get_station_info()
  differences = {station: {} for station in model_entry_exits_dict.keys()}

  for station, model_entry_exits in model_entry_exits_dict.items():
    actual_entry_exits = station_info.loc[station]['Entry_Exits']
    diff = model_entry_exits - actual_entry_exits
    if (actual_entry_exits != 0):
      percentage_diff = round((diff/actual_entry_exits) * 100, 5)
    else:
      diff = 0
      percentage_diff = 0
    differences[station] = {'Actual': actual_entry_exits, 'Model': model_entry_exits, 'Difference': diff, 'Percentage Difference': percentage_diff}

  differences_df = pd.DataFrame.from_dict(differences, orient='index')
  differences_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/station_assignment/{diff_name}")
  print(f"Total actual entry/exits vs model: {differences_df.loc[:, 'Actual'].sum()} vs {round(differences_df.loc[:, 'Model'].sum(), 1)}")
  print(f"Total difference: {round(differences_df.loc[:, 'Difference'].sum(),1)} = {round(differences_df.loc[:, 'Percentage Difference'].mean(), 5)}%")

  return differences_df

def create_model_entry_exits_shapefile(test: str, weighted: bool = False) -> pd.DataFrame:
  """Parse souce station shapefile, create new shapefile with model data"""

  print(f"Writing {test} results to shapefile...")

  if weighted == True:
    shp_name = f"stations_{test}_weighted.shp"
    diff_name = f"{test}_station_weighted_diff.csv"
  else:
    shp_name = f"stations_{test}.shp"
    diff_name = f"{test}_station_diff.csv"

  source_sf = shp.Reader(f"shapefiles/stations/uk_stations_info.shp")
  output_sf = shp.Writer(f"shapefiles/stations/{shp_name}")
  differences_df = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/station_assignment/{diff_name}", index_col=0)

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

# NOTE: Not in use
def get_max_distance_to_any_station(region: Region) -> float:
  zones_centred = get_centred_zone_list(region)
  station_list = get_station_centred_list()

  max_distance_to_any_station = 0

  for station in station_list:
    nearest_distance = station.centre.distance_to(zones_centred[0].centre)

    for zone in zones_centred:
      distance = station.centre.distance_to(zone.centre)

      if distance < nearest_distance:
        nearest_distance = distance

    if nearest_distance > max_distance_to_any_station:
      max_distance_to_any_station = nearest_distance

  return max_distance_to_any_station

def main():
  test = "gb_rail_2015_best_2251"
  region = 'GB'

  # parse_station_shapefile()
  # print(get_station_info())
  # print(get_station_list())

  # ===== Non-weighted assignment =====
  # generate_nearest_stations_to_zones('NW')
  # get_nearest_stations_to_zones('NW')
  # draw_zone_to_station('GB')
  # compare_model_trips_to_entry_exit(test, region)
  # create_model_entry_exits_shapefile(test)

  # ===== Weighted assignment ======
  # print(get_nearest_n_stations_to_zone(ZoneCentred("1", "1", Coord(150000,300000)), get_station_entry_exit_list(), 5, 80000))
  # print(get_max_distance_to_any_station('GB'))

  # Find stations with 0 entry/exits
  # model_entry_exits = weighted_assign_trips_to_stations(test, region, 5, 5000)
  # missing_stations = 0
  # for tlc, entry_exits in model_entry_exits.items():
  #   if entry_exits <= 0:
  #     print("MISSING:", tlc)
  #     missing_stations += 1
  # print("Missing stations:", missing_stations)

  compare_model_trips_to_entry_exit(test, region, weighted=True, n=5, d=5000)
  # create_model_entry_exits_shapefile(test, weighted=True)




if __name__ == "__main__":
  main()