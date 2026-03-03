from math import log, exp, floor
import time
from multiprocessing import Process, Manager, Pool
from os import getpid

from shared import DISTANCE_BANDS, Zone, ZoneSplit, Peak, Region, Mode, Code, ZoneSplit
from rail import Rail, RailParams
from distance import Distance
from parameters import Sensitivity
from size import SizeReader, SizeSplitReader
from trip_end import get_zone_list, get_zone_list_split

class TripModel:
  zone_list: list[Zone]
  rail: Rail
  distance: Distance
  sensitivity: Sensitivity
  size: SizeReader

  def __init__(self, source: str, region: Region, year: int, mode: Mode, rail_params: RailParams = RailParams()):
    print(f"===== Initialising Trip Model for {source} in {region}: =====")
    start = time.process_time()

    self.zone_list: list[Zone] = get_zone_list(region, source)

    self.rail: Rail = Rail(rail_params)
    self.distance: Distance = Distance(region, self.zone_list)

    self.sensitivity: Sensitivity = Sensitivity(mode)
    self.size: SizeReader = SizeReader(year)

    end = time.process_time()
    print(f"===== Trip Model initialised in {end - start}s =====")

  def get_disutility_i_j_l(self, origin: Zone, destination: Zone, distance_band: int, peak: Peak, debug: bool = False) -> float:
    """Get disutility of travel between zones (i, j) at distance band (l) from logsum of modal disutilities
     for each zone pair and distance band (ijl) (Currently only implemented for rail)"""

    if (debug == True):
      start = time.process_time()

    distance = self.distance.get_i_j(origin.code, destination.code)

    # sensitivity_M = self.sensitivity.M[distance_band]
    rail_disutility = self.rail.get_disutility(origin.type, destination.type, distance, distance_band, peak)

    # Since we are only implementing for rail, we do not need to implement the logsum as follows:
    # -(1/sensitivity_M) * log(exp(-sensitivity_M * rail_disutility))
    # This simplifies to:
    disutility_i_j_l = rail_disutility

    if (debug == True):
      end = time.process_time()
      print(f"disutility_i_j_l {origin.code}, {destination.code} in {end - start}s")

    return disutility_i_j_l

  def get_size_i_j_l(self, origin: Zone, destination: Zone, distance_band: int, debug: bool = False) -> float:
    """Get importance of travel between zones (i, j) at distance band (l) given geography of country
     and volume of attractions at destination"""

    if (debug == True):
      start = time.process_time()

    sensitivity_A = self.sensitivity.A[distance_band]
    origin_weight = self.size.get_origin_weight(origin, distance_band)
    max_origin_weight = self.size.get_max_origin_weight(destination, distance_band)

    size_i_j_l = -(1/sensitivity_A) * log(origin_weight / max_origin_weight)

    if (debug == True):
      end = time.process_time()
      print(f"size_i_j_l {origin.code}, {destination.code} in {end - start}s")

    return size_i_j_l

  def get_disutility_i_l(self, origin: Zone, distance_band: int, peak: Peak) -> float:
    """Get disutility of travel from zone (i) at distance band (l) from logsum of disutilities
     to all attraction zones (J) (Currently only implemented for rail)"""

    sensitivity_A = self.sensitivity.A[distance_band]

    disutility_logsum = 0

    for destination in self.distance.get_zones_i_l(origin.code, distance_band):
      disutility_i_J_l = self.get_disutility_i_j_l(origin, destination, distance_band, peak)
      size_i_J_l = self.get_size_i_j_l(origin, destination, distance_band)

      disutility_logsum += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_logsum == 0):
      return 0

    return -(1/sensitivity_A) * log(disutility_logsum)

  def get_trip_productions_i_l(self, origin: Zone, target_band: int, peak: Peak) -> float:
    """Get trip productions from zone (i) at distance band (l) from total trip productions
     of zone"""

    trip_productions_i = origin.productions
    sensitivity_D = self.sensitivity.D
    disutility_i_l = self.get_disutility_i_l(origin, target_band, peak)

    disutility_sum_i_L = 0
    for distance_band in DISTANCE_BANDS:
      disutility_i_L = self.get_disutility_i_l(origin, distance_band, peak)

      # If there are no destinations in dataset within distance band, ignore
      if (disutility_i_L != 0):
        disutility_sum_i_L += exp(-sensitivity_D * disutility_i_L)

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_i_l == 0 or disutility_sum_i_L == 0):
      return 0

    return trip_productions_i * (exp(-sensitivity_D * disutility_i_l) / disutility_sum_i_L)

  def get_trips_I_L(args) -> dict[int, int]:
    """Get trip productions from all zones (i) within start/end index at each distance band (l)"""

    self, peak , start, end = args
    pid = getpid()
    local_zone_list = self.zone_list[start:end]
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
        local_trips_I_L[distance_band] += self.get_trip_productions_i_l(origin, distance_band, peak)

        count += 1
        if (count == next_print):
          end_time = time.process_time()
          percent += percent_increment
          print(f"{pid}: {percent}% completed in {end_time-start_time}s")
          next_print += increment

    end_time = time.process_time()
    print(f"===== {pid}: Process completed in {end_time-start_time}s =====")

    return local_trips_I_L

  def get_total_trips_I_L(self, peak: Peak, cores: int = 10) -> dict[int, int]:
    """Get total trip productions from all zones (i) at each distance band (l)"""

    print(f"===== Calculating Trip Productions for {len(self.zone_list)} zones at {len(DISTANCE_BANDS)} distance bands: =====")
    start_time = time.time()

    # Calculate indices and corresponding tasks to inititate
    index_incr = floor(len(self.zone_list)/cores)
    tasks = []
    for core in range(cores):
      start = index_incr*core

      # Ensure end index matches dataset
      if (core < cores-1):
        end = index_incr*(core+1)
      else:
        end = len(self.zone_list)

      tasks.append((self, peak, start, end))

    # Use Pool to initiate tasks and collect results
    with Pool(processes=cores) as pool:
      results = pool.map(TripModel.get_trips_I_L, tasks)

    # Aggregate results for return
    trips_I_L = {db: 0 for db in DISTANCE_BANDS}
    for distance_band in DISTANCE_BANDS:
      trips_I_L[distance_band] = round(sum(r[distance_band] for r in results))

    end_time = time.time()
    print(f"===== Completed Trip Productions in {end_time - start_time}s =====")

    return trips_I_L

  def get_trips_i_j_l(self, origin: Zone, destination: Zone, peak: Peak) -> float:
    """Get trips from zone (i) to zone (j) at distance band (l) from trip productions
     by distance band from zone (i)"""

    distance_band = self.distance.get_band_i_j(origin.code, destination.code)

    trip_productions_i_l = self.get_trip_productions_i_l(origin, distance_band, peak)
    sensitivity_A = self.sensitivity.A[distance_band]
    disutility_i_j_l = self.get_disutility_i_j_l(origin, destination, distance_band, peak)
    size_i_j_l = self.get_size_i_j_l(origin, destination, distance_band)

    disutility_sum_i_J_l = 0

    for other_destination in self.distance.get_zones_i_l(origin.code, distance_band):
      disutility_i_J_l = self.get_disutility_i_j_l(origin, other_destination, distance_band, peak)
      size_i_J_l = self.get_size_i_j_l(origin, other_destination, distance_band)

      disutility_sum_i_J_l += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_sum_i_J_l == 0):
      return 0

    return trip_productions_i_l * (exp(-sensitivity_A * (disutility_i_j_l + size_i_j_l)) / disutility_sum_i_J_l)

  def get_trips_I_J(args) -> None:
    """Get trips between all origin zones (i) within start/end index to all destination zones (j)"""

    self, peak, start, end, trips_I_J = args
    pid = getpid()
    process_zone_list = self.zone_list[start:end]

    length = len(process_zone_list)*len(self.zone_list)
    count = 0
    percent = 0
    percent_increment = 1
    increment = round(length / (100/percent_increment))
    next_print = increment

    print(f"===== {pid}: Calculating Trip Model for {len(process_zone_list)} zones between ({start}, {end}): =====")
    start_time = time.process_time()

    for origin in process_zone_list:
      trips_i_J = {}

      for destination in self.zone_list:
        if (origin.code != destination.code):
          trips_i_j = self.get_trips_i_j_l(origin, destination, peak)
          trips_i_J[destination.code] = trips_i_j
        else:
          trips_i_J[destination.code] = 0

        count += 1
        if (count == next_print):
          end_time = time.process_time()
          percent += percent_increment
          print(f"{pid}: {percent}% completed in {end_time-start_time}s")
          next_print += increment

      trips_I_J[origin.code] = trips_i_J

    end_time = time.process_time()
    print(f"===== {pid}: Process completed in {end_time-start_time}s =====")

  def get_all_trips_I_J(self, peak: Peak, cores: int = 10) -> dict[Code, dict[Code, float]]:
    """Get trips between all zones (i) to (j) in set of zones under study"""

    print(f"===== Calculating Trip Model for {len(self.zone_list)} zones: =====")
    start_time = time.time()

    # Calculate indices and corresponding tasks to initiate
    index_incr = floor(len(self.zone_list)/cores)
    manager = Manager()
    trips_I_J = manager.dict()
    tasks = []
    for core in range(cores):
      start = index_incr*core

      # Ensure end index matches dataset
      if (core < cores-1):
        end = index_incr*(core+1)
      else:
        end = len(self.zone_list)

      self.get_trips_I_J
      tasks.append((self, peak, start, end, trips_I_J))

    # Use Pool to initiate tasks
    with Pool(processes=cores) as pool:
      pool.map(TripModel.get_trips_I_J, tasks)

    end_time = time.time()
    print(f"===== Trip Model completed in {end_time - start_time}s =====")

    return trips_I_J.copy()

class TripModelSplit:
  zone_list: list[ZoneSplit]
  rail: Rail
  distance: Distance
  sensitivity: Sensitivity
  size: SizeSplitReader

  def __init__(self, test: str, region: Region, year: int, mode: Mode):
    print(f"===== Initialising Trip Model for {test} in {region}: =====")
    start = time.process_time()

    self.zone_list = get_zone_list_split(region, test)

    self.rail = Rail()
    self.distance = Distance(region, self.zone_list)

    self.sensitivity = Sensitivity(mode)
    self.size = SizeSplitReader(year)

    end = time.process_time()
    print(f"===== Trip Model initialised in {end - start}s =====")

  def get_disutility_i_j_l(self, origin: ZoneSplit, destination: ZoneSplit, distance_band: int, peak: Peak, debug: bool = False) -> float:
    """Get disutility of travel between zones (i, j) at distance band (l) from logsum of modal disutilities
     for each zone pair and distance band (ijl) (Currently only implemented for rail)"""

    if (debug == True):
      start = time.process_time()

    distance = self.distance.get_i_j(origin.code, destination.code)

    # sensitivity_M = self.sensitivity.M[distance_band]
    rail_disutility = self.rail.get_disutility(origin.type, destination.type, distance, distance_band, peak)

    # Since we are only implementing for rail, we do not need to implement the logsum as follows:
    # -(1/sensitivity_M) * log(exp(-sensitivity_M * rail_disutility))
    # This simplifies to:
    disutility_i_j_l = rail_disutility

    if (debug == True):
      end = time.process_time()
      print(f"disutility_i_j_l {origin.code}, {destination.code} in {end - start}s")

    return disutility_i_j_l

  def get_size_i_j_l(self, origin: ZoneSplit, destination: ZoneSplit, distance_band: int, peak: Peak, debug: bool = False) -> float:
    """Get importance of travel between zones (i, j) at distance band (l) given geography of country
     and volume of attractions at destination"""

    if (debug == True):
      start = time.process_time()

    sensitivity_A = self.sensitivity.A[distance_band]
    origin_weight = self.size.get_origin_weight(origin, distance_band, peak)
    max_origin_weight = self.size.get_max_origin_weight(destination, distance_band, peak)

    size_i_j_l = -(1/sensitivity_A) * log(origin_weight / max_origin_weight)

    if (debug == True):
      end = time.process_time()
      print(f"size_i_j_l {origin.code}, {destination.code} in {end - start}s")

    return size_i_j_l

  def get_disutility_i_l(self, origin: ZoneSplit, distance_band: int, peak: Peak) -> float:
    """Get disutility of travel from zone (i) at distance band (l) from logsum of disutilities
     to all attraction zones (J) (Currently only implemented for rail)"""

    sensitivity_A = self.sensitivity.A[distance_band]

    disutility_logsum = 0

    for destination in self.distance.get_zones_i_l(origin.code, distance_band):
      disutility_i_J_l = self.get_disutility_i_j_l(origin, destination, distance_band, peak)
      size_i_J_l = self.get_size_i_j_l(origin, destination, distance_band, peak)

      disutility_logsum += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_logsum == 0):
      return 0

    return -(1/sensitivity_A) * log(disutility_logsum)

  def get_trip_productions_i_l(self, origin: ZoneSplit, target_band: int, peak: Peak) -> float:
    """Get trip productions from zone (i) at distance band (l) from total trip productions
     of zone"""

    if (peak == "Peak"):
      trip_productions_i = origin.peak_productions
    else:
      trip_productions_i = origin.interpeak_productions

    sensitivity_D = self.sensitivity.D
    disutility_i_l = self.get_disutility_i_l(origin, target_band, peak)

    disutility_sum_i_L = 0
    for distance_band in DISTANCE_BANDS:
      disutility_i_L = self.get_disutility_i_l(origin, distance_band, peak)

      # If there are no destinations in dataset within distance band, ignore
      if (disutility_i_L != 0):
        disutility_sum_i_L += exp(-sensitivity_D * disutility_i_L)

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_i_l == 0 or disutility_sum_i_L == 0):
      return 0

    return trip_productions_i * (exp(-sensitivity_D * disutility_i_l) / disutility_sum_i_L)

  def get_total_trips_I_L(self) -> dict[int, int]:
    """Get total trip productions from all zones (i) at each distance band (l)"""

    length = len(self.zone_list)*len(DISTANCE_BANDS)
    count = 0
    increment = round(length / 100)
    next_print = increment

    print(f"===== Calculating Trip Productions for {len(self.zone_list)} zones at {len(DISTANCE_BANDS)} distance bands: =====")
    start = time.process_time()

    trips_I_L = {}

    for distance_band in DISTANCE_BANDS:
      total_trips_l = 0

      for origin in self.zone_list:
        total_trips_l += self.get_trip_productions_i_l(origin, distance_band, "Peak")
        total_trips_l += self.get_trip_productions_i_l(origin, distance_band, "Interpeak")

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{round(count/increment)}% = {count}/{length} completed in {end-start}s")
          next_print += increment

      trips_I_L[distance_band] = round(total_trips_l)

    end = time.process_time()
    print(f"===== Completed Trip Productions in {end - start}s =====")

    return trips_I_L

  def get_trips_i_j_l(self, origin: ZoneSplit, destination: ZoneSplit, peak: Peak) -> float:
    """Get trips from zone (i) to zone (j) at distance band (l) from trip productions
     by distance band from zone (i)"""

    distance_band = self.distance.get_band_i_j(origin.code, destination.code)

    trip_productions_i_l = self.get_trip_productions_i_l(origin, distance_band, peak)
    sensitivity_A = self.sensitivity.A[distance_band]
    disutility_i_j_l = self.get_disutility_i_j_l(origin, destination, distance_band, peak)
    size_i_j_l = self.get_size_i_j_l(origin, destination, distance_band, peak)

    disutility_sum_i_J_l = 0

    for other_destination in self.distance.get_zones_i_l(origin.code, distance_band):
      disutility_i_J_l = self.get_disutility_i_j_l(origin, other_destination, distance_band, peak)
      size_i_J_l = self.get_size_i_j_l(origin, other_destination, distance_band, peak)

      disutility_sum_i_J_l += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    if (disutility_sum_i_J_l == 0):
      return 0

    return trip_productions_i_l * (exp(-sensitivity_A * (disutility_i_j_l + size_i_j_l)) / disutility_sum_i_J_l)

  def get_all_trips_I_J(self) -> dict[Code, dict[Code, float]]:
    """Get trips between all zones (i) to (j) in set of zones under study"""

    length = len(self.zone_list)**2
    count = 0
    increment = round(length / 100)
    next_print = increment

    print(f"===== Calculating Trip Model for {len(self.zone_list)} zones: =====")
    start = time.process_time()

    trips_I_J = {}

    for origin in self.zone_list:
      trips_i_J = {}

      for destination in self.zone_list:
        if (origin.code != destination.code):
          trips_i_j = self.get_trips_i_j_l(origin, destination, "Peak")
          trips_i_j += self.get_trips_i_j_l(origin, destination, "Interpeak")
          trips_i_J[destination.code] = trips_i_j
        else:
          trips_i_J[destination.code] = 0

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{count}/{length} completed in {end-start}s")
          next_print += increment

      trips_I_J[origin.code] = trips_i_J

    end = time.process_time()
    print(f"===== Trip Model completed in {end - start}s =====")

    print(trips_I_J)

def main():
  test = "gb_rail_2015"
  region = 'GB'
  year = 2015

  # 1: Create model using parsed trip end data
  trip_model = TripModel(test, region, year, "Rail")

  # 2: Generate trips between all origin/destination zone pairs (I, J)
  # trips_I_J = trip_model.get_all_trips_I_J('Interpeak', 10)
  trips_I_L = trip_model.get_total_trips_I_L('Interpeak', 10)

  # # (Testing):
  # zone_1 = trip_model.zone_list[0]
  # zone_2 = trip_model.zone_list[1]
  # print(zone_1)
  # print(zone_2)

  # print(trip_model.get_disutility_i_j_l(zone_1, zone_2, 2, 'Interpeak'))
  # print(trip_model.get_size_i_j_l(zone_1, zone_2, 2))
  # print(trip_model.get_disutility_i_l(zone_1, 2, 'Interpeak'))
  # print(trip_model.get_trip_productions_i_l(zone_1, 2, 'Interpeak'))

  # # Total trip productions should add up to 0:
  # total_trip_productions = 0
  # for distance_band in DISTANCE_BANDS:
  #   trip_productions_i_l = trip_model.get_trip_productions_i_l(zone_1, distance_band, 'Interpeak')
  #   print(distance_band, trip_productions_i_l)
  #   total_trip_productions += trip_productions_i_l
  # print(total_trip_productions)

  # print(trip_model.get_trips_i_j_l(zone_1, zone_2, 'Interpeak'))

if __name__ == "__main__":
  main()