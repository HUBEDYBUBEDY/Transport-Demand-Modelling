import time
from math import ceil
import multiprocessing as mp

from shared import METRES_TO_MILES, VOT_COMMUTING, VOT_BUSINESS, VOT_OTHER, Peak, Type, Purpose, read_dict, ZoneType, Code
from distance import Distance
from trip_end import get_zone_list

# Average rail speed in mph, NO AVAILABLE DATA, use best estimates based on online sources for each distance band
AVERAGE_RAIL_SPEED_MPH_BASE = {
  1: 60,
  2: 60,
  3: 60,
  4: 60,
  5: 60,
  6: 60,
  7: 60,
  8: 60,
  9: 60,
  10: 60,
  11: 60,
  12: 60,
  13: 60
}

# Average number of interchanges, NO AVAILABLE DATA, use best estimate based on given table
AVERAGE_INTERCHANGES_BASE = {
  1: 0,
  2: 0.2,
  3: 0.4,
  4: 0.6,
  5: 0.8,
  6: 1,
  7: 1.33,
  8: 1.66,
  9: 2,
  10: 2.5,
  11: 3,
  12: 3.5,
  13: 4
}

# Cost per mile in pence, NO AVAILABLE DATA, use average based on survey data
AVERAGE_COST_PER_MILE_BASE = {
  1: 55,
  2: 55,
  3: 55,
  4: 55,
  5: 55,
  6: 55,
  7: 55,
  8: 55,
  9: 55,
  10: 55,
  11: 55,
  12: 55,
  13: 55
}

# Using National Transport Survey trip purposes for surface rail, 2015 (NTS0409)
AVERAGE_COMMUTING = 9
AVERAGE_BUSINESS = 2
AVERAGE_PURPOSE_TOTAL = 20
AVERAGE_OTHER = AVERAGE_PURPOSE_TOTAL - AVERAGE_COMMUTING - AVERAGE_BUSINESS

# Value of time in pence per minute
VALUE_OF_TIME = (VOT_COMMUTING * AVERAGE_COMMUTING + VOT_BUSINESS * AVERAGE_BUSINESS + VOT_OTHER * AVERAGE_OTHER) / (AVERAGE_PURPOSE_TOTAL * 60)

# Proportion of trips by journey purpose for rail, from NTM Analysis
RAIL_PURPOSE_SPLIT: dict[Purpose, float] = {
  'HBW':    1.5,
  'HBEB':   0.2,
  'HBEd':   0.2,
  'HBPB':   0.4,
  'HBRec':  0.6,
  'HBHol':  0.2,
  'NHBEB':  0.1,
  'NHBO':   0.3,
  'All':    3.5,
}


def set_fork():
  """Ensure we use 'fork' on supported systems (this allows shared global read-only memory)"""

  # NOTE: COMMENT OUT ON WINDOWS
  if mp.get_start_method(allow_none=True) != 'fork':
    try:
      mp.set_start_method('fork', force=True)
    except RuntimeError:
      print("Warning: 'fork' not available. Memory usage will be high.")

def init_worker(shared_rail_instance, shared_zone_list, shared_distance):
  """
  This runs once per worker. We set the global variable here.
  Works for MAC/LINUX ONLY:
    On Mac/Linux, this doesn't copy the data; it just points to it,
    sharing the same memory across processes.
    However, on Windows, this will copy the data, creating a new
    copy for each instance in memory.
  """

  global _GLOBAL_RAIL
  _GLOBAL_RAIL = shared_rail_instance

  global _GLOBAL_ZONE_LIST
  _GLOBAL_ZONE_LIST = shared_zone_list

  global _GLOBAL_DISTANCE
  _GLOBAL_DISTANCE = shared_distance

class RailParams:
  speed: dict[int, int]
  interchange: dict[int, float]
  cost: dict[int, int]

  def __init__(self, speed = None, interchange = None, cost = None):
    self.speed = speed
    self.interchange = interchange
    self.cost = cost

  def __repr__(self):
    return f"Speed: {self.speed}\nInterchange: {self.interchange}\nCost: {self.cost}"

class Rail:
  access_egress: dict[Type, dict[str, int]]
  wait_peak: dict[Type, dict[str, int]]
  wait_interpeak: dict[Type, dict[str, int]]

  average_rail_speed_mph: dict[int, int]
  average_interchanges: dict[int, float]
  average_cost_per_mile: dict[int, int]

  disutility_matrix: dict[Code, dict[Code, float]]

  def __init__(self, zone_list: list[ZoneType], distance: Distance, peak: Peak, params: RailParams = RailParams(), cores: int = 6):
    self.access_egress = read_dict("model_data/rail/access_egress_times.csv")
    self.wait_peak = read_dict("model_data/rail/wait_times_peak.csv")
    self.wait_interpeak = read_dict("model_data/rail/wait_times_interpeak.csv")

    self.generate_disutility_model(zone_list, distance, peak, params, cores)

  def generate_disutility_model(self, zone_list: list[ZoneType], distance: Distance, peak: Peak, params: RailParams, cores: int) -> None:
    print("Setting params to:")
    print(params)
    self.average_rail_speed_mph = params.speed if params.speed != None else AVERAGE_RAIL_SPEED_MPH_BASE
    self.average_interchanges = params.interchange if params.interchange != None else AVERAGE_INTERCHANGES_BASE
    self.average_cost_per_mile = params.cost if params.cost != None else AVERAGE_COST_PER_MILE_BASE

    self.disutility_matrix = self.generate_disutility_matrix(zone_list, distance, peak, cores)

  def get_ridetime(self, distance: float, distance_band: int) -> float:
    """Get ridetime in minutes given a distance in metres"""

    return ((distance * METRES_TO_MILES) / (self.average_rail_speed_mph[distance_band])) * 60

  def get_access_egress(self, origin: Type, destination: Type, peak: Peak) -> int:
    """Determine access + egress time for Peak/Interpeak using known table"""

    access = self.access_egress[origin][f'Access {peak}']
    egress = self.access_egress[destination][f'Egress {peak}']

    return access + egress

  def get_wait(self, origin: Type, distance_band: int, peak: Peak) -> float:
    """Determine wait time for Peak/Interpeak using known table"""

    if (peak == 'Peak'):
      return self.wait_peak[origin][str(distance_band)]
    else:
      return self.wait_interpeak[origin][str(distance_band)]

  def get_interconnect(self, distance_band: int) -> float:
    """Get average interchange time"""

    # Allow for 5 minutes per interchange as in NTM
    return self.average_interchanges[distance_band] * 5

  def get_time_components(self, origin: Type, destination: Type, distance: float, distance_band: int, peak: Peak) -> float:
    """Get time components as specified in NTM, using specified weights"""

    ridetime = self.get_ridetime(distance, distance_band)
    access_egress = self.get_access_egress(origin, destination, peak)
    wait = self.get_wait(origin, distance_band, peak)
    interconnect = self.get_interconnect(distance_band)

    return ridetime + 2*access_egress + 2*wait + interconnect

  def get_money_costs(self, distance: float, distance_band: int) -> float:
    """Get average ticket price in pence based on distance"""

    return distance * METRES_TO_MILES * self.average_cost_per_mile[distance_band]

  def calculate_disutility(self, origin: Type, destination: Type, distance: float, distance_band: int, peak: Peak) -> float:
    """Calculate rail disutility in generalised minutes"""

    time_components = self.get_time_components(origin, destination, distance, distance_band, peak)
    money_costs = self.get_money_costs(distance, distance_band)

    return time_components + money_costs/VALUE_OF_TIME

  def generate_partial_disutility_matrix(args) -> dict[Code, dict[Code, float]]:
    """Calculate disutility between all origin zones (i) within start/end index to all destination zones (j)"""
    peak, start, end = args
    disutility_I_J = {}

    for i in range(start, end):
      origin = _GLOBAL_ZONE_LIST[i]
      disutility_i_J = {}

      for destination in _GLOBAL_ZONE_LIST:
        distance_i_j = _GLOBAL_DISTANCE.get_i_j(origin.code, destination.code)
        distance_band_i_j = _GLOBAL_DISTANCE.get_band_i_j(origin.code, destination.code)
        disutility_i_J[destination.code] = _GLOBAL_RAIL.calculate_disutility(origin.type, destination.type, distance_i_j, distance_band_i_j, peak)

      disutility_I_J[origin.code] = disutility_i_J

    return disutility_I_J

  def generate_disutility_matrix(self, zone_list: list[ZoneType], distance: Distance, peak: Peak, cores: int) -> dict[Code, dict[Code, float]]:
    print(f"Generating disutility matrix with {cores} cores...")
    start_time = time.process_time()

    if cores > 1:
      set_fork()

      # Calculate indices and corresponding tasks to inititate
      index_incr = ceil(len(zone_list)/cores)
      tasks = []
      for core in range(cores):
        start = index_incr*core

        # Ensure end index matches dataset
        if (core < cores-1):
          end = index_incr*(core+1)
        else:
          end = len(zone_list)

        tasks.append((peak, start, end))

      # Use Pool to initiate tasks and collect results
      with mp.Pool(processes=cores, initializer=init_worker, initargs=(self,zone_list,distance)) as pool:
        results = pool.map(Rail.generate_partial_disutility_matrix, tasks)

      # Aggregate results for return
      disutility_I_J = {}
      for partial_disutility_matrix in results:
        for key, value in partial_disutility_matrix.items():
          disutility_I_J[key] = value
    else:
      # Single core, run model for entire zone list
      init_worker(self,zone_list,distance)
      disutility_I_J = Rail.generate_partial_disutility_matrix((peak, 0, len(zone_list)))

    end_time = time.process_time()
    print(f"Completed generating disutility matrix in: {end_time - start_time}s")

    return disutility_I_J

  def get_disutility(self, origin: Code, destination: Code) -> float:
    """Get rail disutility in generalised minutes from precalculated matrix"""

    return self.disutility_matrix[origin][destination]


def main():
  zone_list = get_zone_list('GB', "gb_rail_2015")
  distance = Distance('GB', zone_list)

  RAIL = Rail(zone_list, distance, 'Interpeak')

  for origin in zone_list:
    for destination in zone_list:
      precalculated = RAIL.get_disutility(origin.code, destination.code)
      calculated = RAIL.calculate_disutility(origin.type, destination.type, distance.get_i_j(origin.code, destination.code), distance.get_band_i_j(origin.code, destination.code), 'Interpeak')

      if(precalculated != calculated):
        print(f"ERROR: precalculated does not match calculated for zone pair: {origin}, {destination}")

  print("TEST COMPLETE")

  # ===== Unit tests =====
  # print(RAIL.get_ridetime(100000, 10))

  # print(RAIL.get_access_egress(2, 3, 'Interpeak'))

  # print(RAIL.get_wait(1,13,'Peak'))
  # print(RAIL.get_wait(17,1,'Interpeak'))

  # print(RAIL.get_interconnect(3))

  # print(RAIL.get_time_components(1, 1, 1000, 1, 'Peak'))

  # print(RAIL.get_money_costs(1000, 1))

  # print(VALUE_OF_TIME)

  # print(RAIL.calculate_disutility(1, 1, 1000, 1, 'Peak'))


if __name__ == "__main__":
  main()