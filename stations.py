import pandas as pd
import shapefile as shp
import time
import multiprocessing as mp
from os import getpid
from math import ceil, exp
from typing import Literal
from random import choice, gauss, uniform
from argparse import ArgumentParser

from tdm import TripModel
from shared import Coord, Region, Code, ZoneCentred
from zone_info import ZONE_AXIS, get_centred_zone_list

STATION_MODEL_PATH = "model_data/stations/"

CALIBRATION_PATH = "calibration_data/station_assignment"
RESULTS_PATH = "results"
PARAMS_PATH = "params"
REFERENCE_DATA_PATH = "reference_data"

INITIAL_LOG_NAME = "initial_station_assignment_log"
LOG_NAME = "station_assignment_log"

STATION_INFO_COLUMNS = ['Name', 'Entry_Exits', 'Interchanges', 'Region', 'Owner', 'x', 'y']
STATION_DISTANCE_COLUMNS = ['TLC', 'Distance']

TLC = str
Param = Literal["n", "d"]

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

class StationAssignmentCalibration:
  log: pd.DataFrame

  def __init__(self):
    self.log = pd.read_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/{LOG_NAME}.csv", index_col='Index')

  def get_best_log(self) -> dict:
    best_index = self.log.idxmin(numeric_only=True)['av_diff']
    best_log = self.log.iloc[best_index].to_dict()
    return {key: value for key, value in best_log.items()}

  def get_latest_log(self) -> dict:
    best_log = self.log.iloc[len(self.log)-1].to_dict()
    return {key: value for key, value in best_log.items()}

  def get_best_diff(self) -> float:
    return self.log['av_diff'].min()

  def save_log(self, n: int, d: float, av_diff: float, min_diff: float, max_diff: float, total_diff: float, abs_diff: float, accept: Literal['improved', 'explore', 'ignored'], temp: float, start: int, end: int) -> None:
    index = len(self.log)
    row = {"n": n, "d": d, "av_diff": round(av_diff, 5), "min_diff": round(min_diff, 1), "max_diff": round(max_diff,1), "total_diff": round(total_diff, 1), "abs_diff": round(abs_diff, 1),"accept": accept, "temp": temp, "start": start, "end": end}
    self.log.loc[index] = row
    self.log.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/{LOG_NAME}.csv")

  def simulated_annealing(self, test: str, N: int = 0, resume: bool = False, cores: int = 6) -> None:
    """Start simulated annealing for given number of iterations"""

    print("===== Initialising Simulated Annealing: =====")

    ALPHA = 0.99

    if (resume == False):
      # Initialise from best current parameters
      self.inital_log = self.get_best_log()
      T = 0.22
      START = len(self.log)
      END = len(self.log) + N - 1
    else:
      # Initialise from latest parameters, restore temperature, start, end, N values
      self.inital_log = self.get_latest_log()
      T = self.inital_log['temp'] * ALPHA
      START = self.inital_log['start']
      END = self.inital_log['end']
      N = END - START + 1

    print(self.inital_log)

    n = self.inital_log['n']
    d = self.inital_log['d']
    prev_diff = self.inital_log['av_diff']
    trip_matrix = get_trip_matrix(test)
    zones = get_centred_zone_list('GB')
    stations = get_station_entry_exit_list()

    while(len(self.log) <= END):
      # Select random parameter to adjust
      param: Param = choice(["n", "d"])

      # Adjust n or d by random perturbation
      old_n = n
      old_d = d
      if (param == "n"):
        if n == 1:
          n += 1
        else:
          adjust = choice([1, -1])
          n += adjust
      elif (param == "d"):
        adjust = gauss(0, 100)
        d = max(0, d + adjust)

      # Run simulation and determine accuracy
      print(f"===== Simulation {len(self.log)-START+1}/{N}: =====")
      abs_diff, total_diff, av_diff, min_diff, max_diff = compare_model_trips_to_entry_exit("/simulated_annealing/current", trip_matrix, weighted=True, zones=zones, stations=stations, n=n, d=d, cores=cores)
      print(f"===== Simulation {len(self.log)} complete with {av_diff}% average difference =====")

      # Probability of exploring non-improved value in random walk
      p = exp(-(abs(abs(av_diff) - abs(prev_diff))) / T)

      if(abs(av_diff) < abs(prev_diff)):
        # If accuracy improved, save new parameters
        print(f"Accuracy improved ({av_diff} < {prev_diff})")
        self.save_log(n, d, av_diff, min_diff, max_diff, total_diff, abs_diff, 'improved', T, START, END)
        prev_diff = av_diff
      elif(p > uniform(0, 1)):
        # If accuracy not improved, check for random walk
        print(f"Accuracy not improved ({av_diff} > {prev_diff}), exploring with (p = {p}) in random walk")
        self.save_log(n, d, av_diff, min_diff, max_diff, total_diff, abs_diff, 'explore', T, START, END)
        prev_diff = av_diff
      else:
        # Otherwise, restore old parameters
        print(f"Accuracy not improved ({av_diff} > {prev_diff}), restoring old parameters...")
        self.save_log(n, d, av_diff, min_diff, max_diff, total_diff, abs_diff, 'ignored', T, START, END)
        n = old_n
        d = old_d

      T = ALPHA * T


def set_fork():
  """Ensure we use 'fork' on supported systems (this allows shared global read-only memory)"""

  # NOTE: COMMENT OUT ON WINDOWS
  if mp.get_start_method(allow_none=True) != 'fork':
    try:
      mp.set_start_method('fork', force=True)
    except RuntimeError:
      print("Warning: 'fork' not available. Memory usage will be high.")

def init_worker(shared_trip_matrix, shared_zone_list, shared_station_list, shared_nearest_n_stations_to_zones):
  """
  This runs once per worker. We set the global variable here.
  Works for MAC/LINUX ONLY:
    On Mac/Linux, this doesn't copy the data; it just points to it,
    sharing the same memory across processes.
    However, on Windows, this will copy the data, creating a new
    copy for each instance in memory.
  """

  global _GLOBAL_TRIP_MATRIX
  _GLOBAL_TRIP_MATRIX = shared_trip_matrix

  global _GLOBAL_ZONE_LIST
  _GLOBAL_ZONE_LIST = shared_zone_list

  global _GLOBAL_STATION_LIST
  _GLOBAL_STATION_LIST = shared_station_list

  global _GLOBAL_NEAREST_N_STATIONS_TO_ZONES
  _GLOBAL_NEAREST_N_STATIONS_TO_ZONES = shared_nearest_n_stations_to_zones

def parse_entry_exit_csv(source: str) -> pd.DataFrame:
  # Read trip-end data from input csv
  ee_df = pd.read_csv(f"{CALIBRATION_PATH}/{REFERENCE_DATA_PATH}/{source}.csv")

  # The exported format is always the same
  # so we can use specific indexes/labels to locate relevant data

  # Format with more relevant columns/index
  ee_df = ee_df.drop(columns={'Main origin or destination station','Number of journeys to or from main origin or destination station','Data source or adjustments','Estimates supplemented by local ticketing data or by retailing organisation','Quality limitations','Additional information','Station group'})

  # Remove commas
  ee_df = ee_df.replace(',','',regex=True)

  # Save to csv
  ee_df.to_csv(f"{CALIBRATION_PATH}/{REFERENCE_DATA_PATH}/{source}_parsed.csv")

  return ee_df

def parse_station_shapefile(source: str) -> pd.DataFrame:
  """Parse station shapefiles to generate combined info using ORR data"""

  station_sf = shp.Reader(f"shapefiles/stations/uk_stations_parsed.shp")
  station_info_sf = shp.Writer(f"shapefiles/stations/uk_stations_info.shp")
  station_df = pd.read_csv(f"{CALIBRATION_PATH}/{REFERENCE_DATA_PATH}/{source}.csv")
  station_info_filename = f"{CALIBRATION_PATH}/{REFERENCE_DATA_PATH}/station_info.csv"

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

  return pd.read_csv(f"{CALIBRATION_PATH}/{REFERENCE_DATA_PATH}/station_info.csv", index_col=0)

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

def get_total_trips_I_J_df(trip_model: TripModel, test: str, cores: int = 10) -> pd.DataFrame:
  """Generate yearly trips between each NTEM zone pair, save to csv"""

  # Generate total yearly trips between each NTEM zone pair
  total_trips_I_J = trip_model.get_all_trips_I_J(cores)

  trips_df = pd.DataFrame.from_dict(total_trips_I_J)

  trips_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}.csv")

  return trips_df

def read_total_trips_I_J(test: str) -> pd.DataFrame:
  return pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}.csv", index_col=0)

def assign_trips_to_stations(trip_matrix: dict[Code, dict[Code, float]], region: Region) -> dict[TLC, float]:
  """Read trips csv and assign to nearest station"""

  nearest_stations = get_nearest_stations_to_zones(region)

  print(f"Assigning to stations...")
  start_time = time.time()

  model_entry_exits = {station: 0 for station in nearest_stations.values()}

  for origin, trip_pairs in trip_matrix.items():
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

def get_trip_matrix(test: str) -> dict[Code, dict[Code, float]]:
  print(f"Reading {test} trip matrix csv...")
  start_time = time.time()

  total_trips_df = read_total_trips_I_J(test)
  total_trips_dict = total_trips_df.to_dict()

  end_time = time.time()
  print(f"Completed in {end_time-start_time}")

  return total_trips_dict

def partial_weighted_assign_trips_to_stations(args) -> dict[TLC, float]:
  start, end = args
  pid = getpid()

  print(f"{pid}: Assigning trips from {end-start} zones between ({start}, {end})")
  start_time = time.process_time()

  partial_model_entry_exits = {station.tlc: 0 for station in _GLOBAL_STATION_LIST}

  for i in range(start, end):
    origin = _GLOBAL_ZONE_LIST[i].code
    trip_pairs = _GLOBAL_TRIP_MATRIX[origin]

    for destination, trips in trip_pairs.items():
      # Convert from daily to yearly trips
      trips *= 365

      # For each set of trips between origin/destination pair:
      # 1. add entries to nearest n origin stations, weighted by actual entry/exits
      nearest_n_stations_to_destination, total_entry_exits = _GLOBAL_NEAREST_N_STATIONS_TO_ZONES[origin]
      for station in nearest_n_stations_to_destination:
        partial_model_entry_exits[station.tlc] += trips * (station.entry_exits/total_entry_exits)

      # 1. add exits to nearest n destination stations, weighted by actual entry/exits
      nearest_n_stations_to_destination, total_entry_exits = _GLOBAL_NEAREST_N_STATIONS_TO_ZONES[destination]
      for station in nearest_n_stations_to_destination:
        partial_model_entry_exits[station.tlc] += trips * (station.entry_exits/total_entry_exits)

  end_time = time.process_time()
  print(f"{pid}: Process completed in {end_time-start_time}s")

  return partial_model_entry_exits

def weighted_assign_trips_to_stations(trip_matrix: dict[Code, dict[Code, float]], zones: list[ZoneCentred], stations: list[StationEntryExit], n: int, d: int, cores: int) -> dict[TLC, float]:
  print(f"===== Weighted assign trips to stations using n={n}, d={d}: =====")
  total_start_time = time.time()

  set_fork()

  # Calculate indices and corresponding tasks to inititate
  index_incr = ceil(len(zones)/cores)
  tasks = []
  for core in range(cores):
    start = index_incr*core

    # Ensure end index matches dataset
    if (core < cores-1):
      end = index_incr*(core+1)
    else:
      end = len(zones)

    tasks.append((start, end))


  print(f"Calculating nearest {n} stations to each zone within {d}m...")
  start_time = time.process_time()

  # Calculate nearest n stations within threshold for each zone
  nearest_n_stations_to_zones: dict[Code, tuple[list[StationEntryExitDistance], int]] = {}
  # for i in range(start, end):
  #   zone = _GLOBAL_ZONE_LIST[i]
  for zone in zones:
    nearest_n_stations_to_zones[zone.code] = get_nearest_n_stations_to_zone(zone, stations, n, d)

  end_time = time.process_time()
  print(f"Completed in {end_time-start_time}s")

  # Use Pool to initiate tasks and collect results
  with mp.Pool(processes=cores, initializer=init_worker, initargs=(trip_matrix, zones, stations, nearest_n_stations_to_zones,)) as pool:
    results = pool.map(partial_weighted_assign_trips_to_stations, tasks)

  # Aggregate results for return
  model_entry_exits = {station.tlc: 0 for station in stations}
  for station in stations:
    model_entry_exits[station.tlc] = round(sum(r[station.tlc] for r in results))

  total_end_time = time.time()
  print(f"===== Completed in {total_end_time-total_start_time} =====")

  return model_entry_exits

def compare_model_trips_to_entry_exit(test: str, trip_matrix: dict[Code, dict[Code, float]], region: Region = 'GB', weighted: bool = False, zones: list[ZoneCentred] = [], stations: list[StationEntryExit] = [], n: int = 5, d: float = 5000, cores: int = 6) -> tuple[float, float, float]:
  """Calculate absolute/percentage difference with each station and return"""

  if (weighted == True):
    print(f"Calculating weighted difference between actual/model entry/exits per station in {test}...")
    diff_name = f"{test}_station_weighted_diff.csv"
    model_entry_exits_dict = weighted_assign_trips_to_stations(trip_matrix, zones, stations, n, d, cores)
  else:
    print(f"Calculating difference between actual/model entry/exits per station in {test}...")
    diff_name = f"{test}_station_diff.csv"
    model_entry_exits_dict = assign_trips_to_stations(trip_matrix, region)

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
  differences_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{diff_name}")
  absolute_diff = round(differences_df.loc[:, 'Difference'].sum(),1)
  overall_percent_diff = absolute_diff/differences_df.loc[:, 'Actual'].sum() * 100

  average_percent_diff = round(differences_df.loc[:, 'Percentage Difference'].abs().mean(), 5)

  min_diff = round(differences_df.loc[:, 'Percentage Difference'].min(), 5)
  max_diff = round(differences_df.loc[:, 'Percentage Difference'].max(), 5)

  print(f"Total actual entry/exits vs model: {differences_df.loc[:, 'Actual'].sum()} vs {round(differences_df.loc[:, 'Model'].sum(), 1)}")
  print(f"Absolute difference: {absolute_diff}")
  print(f"Total % difference: {overall_percent_diff}")
  print(f"Average % difference: {average_percent_diff}% (min: {min_diff}%, max: {max_diff}%)")

  return absolute_diff, overall_percent_diff, average_percent_diff, min_diff, max_diff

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
  differences_df = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{diff_name}", index_col=0)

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

# (function for testing - not in use)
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

def get_parser() -> ArgumentParser:
  parser = ArgumentParser(
    prog="Calibrate",
    description="Run simulated annealing for a specified number of iterations, using the best existing parameter set"
  )

  parser.add_argument(
    "-t",
    type=str,
    help="test"
  )
  parser.add_argument(
    "-N",
    default=0,
    type=int,
    help="Number of iterations"
  )
  parser.add_argument(
    "-r",
    action="store_true",
    help="Will resume current simulated annealing run if set (ignores N)"
  )
  parser.add_argument(
    "-c",
    default=12,
    type=int,
    help="Number of cores to use in multiprocessing"
  )

  return parser

def main():
  # ====== Simulated Annealing =====
  parser = get_parser()
  args = parser.parse_args()

  # test = "gb_rail_2015_test"
  # test = "gb_rail_2025_best_4"

  # Use command line spec
  # if args.N != 0 or args.r == True:
  #   # Run simulated annealing for specified number of simulations
  #   station_assignment_calibration = StationAssignmentCalibration()
  #   station_assignment_calibration.simulated_annealing(test, args.N, args.r, args.c)
  #   return
  # else:
  #   print("Need N>0 or resume!")

  # return

  test = args.t
  region = 'GB'

  # ===== Parse station entry/exit data for test =====
  # print(parse_entry_exit_csv("station_entry_exit_2025"))
  # parse_station_shapefile("station_entry_exit_2025"))
  # print(get_station_info())
  # print(get_station_list())

  # ===== Nearest Assignment =====
  # generate_nearest_stations_to_zones('NW')
  # get_nearest_stations_to_zones('NW')
  # draw_zone_to_station('GB')
  # trip_matrix = get_trip_matrix(test)
  # compare_model_trips_to_entry_exit(test, trip_matrix, region=region)
  # create_model_entry_exits_shapefile(test)

  # ===== Weighted Nearest Assignment ======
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

  trip_matrix = get_trip_matrix(test)
  zones = get_centred_zone_list(region)
  stations = get_station_entry_exit_list()
  # compare_model_trips_to_entry_exit(test, trip_matrix, weighted=True, zones=zones, stations=stations, n=5, d=5000, cores=10)
  compare_model_trips_to_entry_exit(test, trip_matrix, weighted=True, zones=zones, stations=stations, n=33, d=5516.316401948008, cores=10)
  create_model_entry_exits_shapefile(test, weighted=True)




if __name__ == "__main__":
  main()