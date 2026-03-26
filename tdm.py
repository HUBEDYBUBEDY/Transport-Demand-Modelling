from math import log, exp, ceil
import time
import multiprocessing as mp
from os import getpid

from shared import DISTANCE_BANDS, Zone, Peak, Region, Mode, Code
from rail import Rail, RailParams
from distance import Distance
from parameters import Sensitivity
from size import SizeReader
from trip_end import get_zone_list

def set_fork():
  """Ensure we use 'fork' on supported systems (this allows shared global read-only memory)"""

  # NOTE: COMMENT OUT ON WINDOWS
  if mp.get_start_method(allow_none=True) != 'fork':
    try:
      mp.set_start_method('fork', force=True)
    except RuntimeError:
      print("Warning: 'fork' not available. Memory usage will be high.")

def init_worker(shared_trip_model_instance):
  """
  This runs once per worker. We set the global variable here.
  Works for MAC/LINUX ONLY:
    On Mac/Linux, this doesn't copy the data; it just points to it,
    sharing the same memory across processes.
    However, on Windows, this will copy the data, creating a new
    copy for each instance in memory.
  """

  global _GLOBAL_TRIP_MODEL
  _GLOBAL_TRIP_MODEL = shared_trip_model_instance

class TripModel:
  peak: Peak
  zone_list: list[Zone]
  rail: Rail
  distance: Distance
  sensitivity: Sensitivity
  size_matrix: dict[Code, dict[Code, float]]

  def __init__(self, source: str, region: Region, year: int, mode: Mode, peak: Peak, rail_params: RailParams = RailParams(), cores: int = 6):
    print(f"===== Initialising Trip Model for {source} in {region}: =====")
    start = time.process_time()
    self.peak = peak

    self.zone_list = get_zone_list(region, source)

    self.distance = Distance(region, self.zone_list)
    self.rail = Rail(self.zone_list, self.distance, peak, rail_params, cores)

    self.sensitivity = Sensitivity(mode)
    self.size_matrix = self.generate_size_matrix(year)

    end = time.process_time()
    print(f"===== Trip Model initialised in {end - start}s =====")

  def generate_disutility_model(self, params: RailParams, cores: int = 6):
    self.rail.generate_disutility_model(self.zone_list, self.distance, self.peak, params, cores)

  def generate_size_matrix(self, year: int):
    size = SizeReader(year)

    print(f"Generating size matrix...")
    start = time.process_time()

    size_matrix = {origin.code: {} for origin in self.zone_list}

    for origin in self.zone_list:
      for destination in self.zone_list:
        distance_band = self.distance.get_band_i_j(origin.code, destination.code)
        sensitivity_A = self.sensitivity.A[distance_band]
        origin_weight = size.get_origin_weight(origin, distance_band)
        max_origin_weight = size.get_max_origin_weight(destination, distance_band)

        if(max_origin_weight > 0):
          size_matrix[origin.code][destination.code] = -(1/sensitivity_A) * log(origin_weight / max_origin_weight)

    end = time.process_time()
    print(f"Completed generating size matrix in: {end - start}s")

    return size_matrix

  def get_disutility_i_j_l(self, origin: Zone, destination: Zone) -> float:
    """Get disutility of travel between zones (i, j) at distance band (l) from logsum of modal disutilities
     for each zone pair and distance band (ijl) (Currently only implemented for rail)"""

    # # Since we are only implementing for rail, we do not need to consider other modes or apply M sensitivity:
    # sensitivity_M = self.sensitivity.M[distance_band]
    # rail_disutility = self.rail.get_disutility(origin.code, destination.code)

    # # Since we are only implementing for rail, we do not need to implement the logsum as follows:
    # # -(1/sensitivity_M) * log(exp(-sensitivity_M * rail_disutility))
    # # This simplifies to:
    # disutility_i_j_l = rail_disutility

    return self.rail.get_disutility(origin.code, destination.code)

  def get_size_i_j_l(self, origin: Zone, destination: Zone) -> float:
    """Get importance of travel between zones (i, j) at distance band (l) given geography of country
     and volume of attractions at destination"""

    return self.size_matrix[origin.code][destination.code]

  def get_disutility_i_l(self, origin: Zone, distance_band: int) -> float:
    """Get disutility of travel from zone (i) at distance band (l) from logsum of disutilities
     to all attraction zones (J) (Currently only implemented for rail)"""

    sensitivity_A = self.sensitivity.A[distance_band]

    disutility_logsum = 0

    for destination in self.distance.get_zones_i_l(origin.code, distance_band):
      disutility_i_J_l = self.get_disutility_i_j_l(origin, destination)
      size_i_J_l = self.get_size_i_j_l(origin, destination)

      disutility_logsum += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_logsum == 0):
      return 0

    return -(1/sensitivity_A) * log(disutility_logsum)

  def get_trip_productions_i_l(self, origin: Zone, target_band: int) -> float:
    """Get trip productions from zone (i) at distance band (l) from total trip productions
     of zone"""

    trip_productions_i = origin.productions
    sensitivity_D = self.sensitivity.D
    disutility_i_l = self.get_disutility_i_l(origin, target_band)

    disutility_sum_i_L = 0
    for distance_band in DISTANCE_BANDS:
      disutility_i_L = self.get_disutility_i_l(origin, distance_band)

      # If there are no destinations in dataset within distance band, ignore
      if (disutility_i_L != 0):
        disutility_sum_i_L += exp(-sensitivity_D * disutility_i_L)

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_i_l == 0 or disutility_sum_i_L == 0):
      return 0

    return trip_productions_i * (exp(-sensitivity_D * disutility_i_l) / disutility_sum_i_L)

  def get_trips_I_L(args) -> dict[int, float]:
    """Get trip productions from all zones (i) within start/end index at each distance band (l)"""

    start, end = args
    pid = getpid()
    local_zone_list = _GLOBAL_TRIP_MODEL.zone_list[start:end]
    local_trips_I_L = {db: 0.0 for db in DISTANCE_BANDS}

    length = len(local_zone_list)*len(DISTANCE_BANDS)
    count = 0
    percent = 0
    percent_increment = 10
    increment = round(length / percent_increment)
    next_print = increment

    print(f"===== {pid}: Calculating Trip Productions for {len(local_zone_list)} zones between ({start}, {end}): =====")
    start_time = time.process_time()

    for distance_band in DISTANCE_BANDS:
      for origin in local_zone_list:
        local_trips_I_L[distance_band] += _GLOBAL_TRIP_MODEL.get_trip_productions_i_l(origin, distance_band)

        count += 1
        if (count == next_print):
          end_time = time.process_time()
          percent += percent_increment
          print(f"{pid}: {percent}% completed in {end_time-start_time}s")
          next_print += increment

    end_time = time.process_time()
    print(f"===== {pid}: Process completed in {end_time-start_time}s =====")

    return local_trips_I_L

  def get_total_trips_I_L(self, cores: int = 10) -> dict[int, int]:
    """Get total trip productions from all zones (i) at each distance band (l)"""

    print(f"===== Calculating Trip Productions for {len(self.zone_list)} zones at {len(DISTANCE_BANDS)} distance bands: =====")
    start_time = time.time()

    set_fork()

    # Calculate indices and corresponding tasks to inititate
    index_incr = ceil(len(self.zone_list)/cores)
    tasks = []
    for core in range(cores):
      start = index_incr*core

      # Ensure end index matches dataset
      if (core < cores-1):
        end = index_incr*(core+1)
      else:
        end = len(self.zone_list)

      tasks.append((start, end))

    # Use Pool to initiate tasks and collect results
    with mp.Pool(processes=cores, initializer=init_worker, initargs=(self,)) as pool:
      results = pool.map(TripModel.get_trips_I_L, tasks)

    # Aggregate results for return
    trips_I_L = {db: 0 for db in DISTANCE_BANDS}
    for distance_band in DISTANCE_BANDS:
      trips_I_L[distance_band] = round(sum(r[distance_band] for r in results))

    end_time = time.time()
    print(f"===== Completed Trip Productions in {end_time - start_time}s =====")

    return trips_I_L

  def get_trips_i_j_l(self, origin: Zone, destination: Zone) -> float:
    """Get trips from zone (i) to zone (j) at distance band (l) from trip productions
     by distance band from zone (i)"""

    distance_band = self.distance.get_band_i_j(origin.code, destination.code)

    trip_productions_i_l = self.get_trip_productions_i_l(origin, distance_band)
    sensitivity_A = self.sensitivity.A[distance_band]
    disutility_i_j_l = self.get_disutility_i_j_l(origin, destination)
    size_i_j_l = self.get_size_i_j_l(origin, destination)

    disutility_sum_i_J_l = 0

    for other_destination in self.distance.get_zones_i_l(origin.code, distance_band):
      disutility_i_J_l = self.get_disutility_i_j_l(origin, other_destination)
      size_i_J_l = self.get_size_i_j_l(origin, other_destination)

      disutility_sum_i_J_l += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_sum_i_J_l == 0):
      return 0

    return trip_productions_i_l * (exp(-sensitivity_A * (disutility_i_j_l + size_i_j_l)) / disutility_sum_i_J_l)

  def get_trips_I_J(args) -> dict[Code, dict[Code, float]]:
    """Get trips between all origin zones (i) within start/end index to all destination zones (j)"""

    start, end = args
    pid = getpid()
    local_zone_list = _GLOBAL_TRIP_MODEL.zone_list[start:end]
    local_trips_I_J = {}

    length = len(local_zone_list)*len(_GLOBAL_TRIP_MODEL.zone_list)
    count = 0
    percent = 0
    percent_increment = 1
    increment = round(length / (100/percent_increment))
    next_print = increment

    print(f"===== {pid}: Calculating Trip Model for {len(local_zone_list)} zones between ({start}, {end}): =====")
    start_time = time.process_time()

    for origin in local_zone_list:
      trips_i_J = {}

      for destination in _GLOBAL_TRIP_MODEL.zone_list:
        if (origin.code != destination.code):
          trips_i_j = _GLOBAL_TRIP_MODEL.get_trips_i_j_l(origin, destination)
          trips_i_J[destination.code] = trips_i_j
        else:
          trips_i_J[destination.code] = 0

        count += 1
        if (count == next_print):
          end_time = time.process_time()
          percent += percent_increment
          print(f"{pid}: {percent}% completed in {end_time-start_time}s")
          next_print += increment

      local_trips_I_J[origin.code] = trips_i_J

    end_time = time.process_time()
    print(f"===== {pid}: Process completed in {end_time-start_time}s =====")

    return local_trips_I_J

  def get_all_trips_I_J(self, cores: int = 10) -> dict[Code, dict[Code, float]]:
    """Get trips between all zones (i) to (j) in set of zones under study"""

    print(f"===== Calculating Trip Model for {len(self.zone_list)} zones: =====")
    start_time = time.time()

    if cores > 1:
      set_fork()

      # Calculate indices and corresponding tasks to initiate
      index_incr = ceil(len(self.zone_list)/cores)
      tasks = []
      for core in range(cores):
        start = index_incr*core

        # Ensure end index matches dataset
        if (core < cores-1):
          end = index_incr*(core+1)
        else:
          end = len(self.zone_list)

        tasks.append((start, end))

      # Use Pool to initiate tasks and collect results
      with mp.Pool(processes=cores, initializer=init_worker, initargs=(self,)) as pool:
        results = pool.map(TripModel.get_trips_I_J, tasks)

      # Aggregate results for return
      trips_I_J = {}
      for partial_trips_I_J in results:
        for key, value in partial_trips_I_J.items():
          trips_I_J[key] = value
    else:
      # Single core, run model for entire zone list in single
      init_worker(self)
      trips_I_J = TripModel.get_trips_I_J((0, len(self.zone_list)))

    end_time = time.time()
    print(f"===== Trip Model completed in {end_time - start_time}s =====")

    return trips_I_J

def main():
  # test = "gm_rail_2025"
  # region = 'NW'
  # year = 2025

  test = "gb_rail_2015"
  region = 'GB'
  year = 2015

  # 1: Create model using parsed trip end data
  trip_model = TripModel(test, region, year, "Rail", 'Interpeak', cores=6)

  # 2: Generate total trips at each distance band L
  trips_I_L = trip_model.get_total_trips_I_L(cores=6)
  # OR Generate trips between all origin/destination zone pairs (I, J)
  trips_I_J = trip_model.get_all_trips_I_J(cores=6)


  # ===== (Testing) =====
  # zone_1 = trip_model.zone_list[0]
  # zone_2 = trip_model.zone_list[1]
  # print(zone_1)
  # print(zone_2)

  # print(trip_model.get_disutility_i_j_l(zone_1, zone_2))
  # print(trip_model.get_size_i_j_l(zone_1, zone_2))
  # print(trip_model.get_disutility_i_l(zone_1, 2))
  # print(trip_model.get_trip_productions_i_l(zone_1, 2))

  # # Total trip productions should add up to 0:
  # total_trip_productions = 0
  # for distance_band in DISTANCE_BANDS:
  #   trip_productions_i_l = trip_model.get_trip_productions_i_l(zone_1, distance_band)
  #   print(distance_band, trip_productions_i_l)
  #   total_trip_productions += trip_productions_i_l
  # print(total_trip_productions)

  # print(trip_model.get_trips_i_j_l(zone_1, zone_2))

if __name__ == "__main__":
  main()