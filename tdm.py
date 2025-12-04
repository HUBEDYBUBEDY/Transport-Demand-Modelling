import pandas as pd
from math import log, exp
import time

from shared import DISTANCE_BANDS, Zone, Peak, Region, Mode, Code, Zone
from zone_info import ZONE_AXIS, get_zone_types
from rail import Rail
from distance import Distance
from parameters import Sensitivity
from size import Size


TRIP_END_PATH = "trip_end_data/"


class TripModel:
  def __init__(self, test: str, region: Region, mode: Mode):
    print(f"===== Initialising Trip Model for {test} in {region}: =====")
    start = time.process_time()

    self.zone_list: list[Zone] = TripModel.get_zone_list(region, test)

    self.rail: Rail = Rail()
    self.distance: Distance = Distance(region)

    self.sensitivity: Sensitivity = Sensitivity(mode)
    self.size: Size = Size(self.zone_list, self.distance)

    end = time.process_time()
    print(f"===== Trip Model initialised in {end - start}s =====")

  def get_zone_list(region: Region, test: str) -> list[Zone]:
    te_df = read_parsed_trip_end_csv(test)
    zone_types = get_zone_types(region)
    zones = []

    for r in te_df.itertuples(index=True):
      zones.append(Zone(r.Index, zone_types[r.Index], r.Origin, r.Destination))

    return zones

  def get_disutility_i_j_l(self, origin: Zone, destination: Zone, peak: Peak, debug: bool = False) -> float:
    """Get disutility of travel between zones (i, j) at distance band (l) from logsum of modal disutilities
     for each zone pair and distance band (ijl) (Currently only implemented for rail)"""

    if (debug == True):
      start = time.process_time()

    distance = self.distance.get_i_j(origin.code, destination.code)
    distance_band = self.distance.get_band_i_j(origin.code, destination.code)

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

  def get_size_i_j_l(self, origin: Zone, destination: Zone, debug: bool = False) -> float:
    """Get importance of travel between zones (i, j) at distance band (l) given geography of country
     and volume of attractions at destination"""

    if (debug == True):
      start = time.process_time()

    distance_band = self.distance.get_band_i_j(origin.code, destination.code)

    sensitivity_A = self.sensitivity.A[distance_band]
    origin_weight = self.size.get_origin_weight(origin, distance_band)
    max_origin_weight = self.size.get_max_origin_weight(destination, distance_band)

    size_i_j_l = -(1/sensitivity_A) * log(origin_weight / max_origin_weight)

    if (debug == True):
      end = time.process_time()
      print(f"size_i_j_l {origin.code}, {destination.code} in {end - start}s")

    return size_i_j_l

  def get_disutility_i_l(self, origin: Zone, target_band: int, peak: Peak) -> float:
    """Get disutility of travel from zone (i) at distance band (l) from logsum of disutilities
     to all attraction zones (J) (Currently only implemented for rail)"""
    
    sensitivity_A = self.sensitivity.A[target_band]

    disutility_logsum = 0

    for destination in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and destination.code != origin.code):
        disutility_i_J_l = self.get_disutility_i_j_l(origin, destination, peak)
        size_i_J_l = self.get_size_i_j_l(origin, destination)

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

  def get_total_trips_I_L(self, peak: Peak) -> dict[int, int]:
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
        total_trips_l += self.get_trip_productions_i_l(origin, distance_band, peak)

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{count}/{length} completed in {end-start}s")
          next_print += increment

      trips_I_L[distance_band] = round(total_trips_l)

    end = time.process_time()
    print(f"===== Completed Trip Productions in {end - start}s =====")

    return trips_I_L

  def get_trips_i_j_l(self, origin: Zone, destination: Zone, peak: Peak) -> float:
    """Get trips from zone (i) to zone (j) at distance band (l) from trip productions
     by distance band from zone (i)"""

    # TODO: Pass this directly instead of calculating in each function?
    target_band = self.distance.get_band_i_j(origin.code, destination.code)

    trip_productions_i_l = self.get_trip_productions_i_l(origin, target_band, peak)
    sensitivity_A = self.sensitivity.A[target_band]
    disutility_i_j_l = self.get_disutility_i_j_l(origin, destination, peak)
    size_i_j_l = self.get_size_i_j_l(origin, destination)

    disutility_sum_i_J_l = 0

    for destination in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and destination.code != origin.code):
        disutility_i_J_l = self.get_disutility_i_j_l(origin, destination, peak)
        size_i_J_l = self.get_size_i_j_l(origin, destination)

        disutility_sum_i_J_l += exp(-sensitivity_A * (disutility_i_J_l + size_i_J_l))

    # If there are no destinations in dataset within distance band, return 0
    # TODO: Is this needed?
    if (disutility_sum_i_J_l == 0):
      return 0

    return trip_productions_i_l * (exp(-sensitivity_A * (disutility_i_j_l + size_i_j_l)) / disutility_sum_i_J_l)

  def get_all_trips_I_J(self, peak: Peak) -> dict[Code, dict[Code, float]]:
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
          trips_i_j = self.get_trips_i_j_l(origin, destination, peak)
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

def parse_trip_end_csv(test: str) -> pd.DataFrame:
  # Read trip-end data from input csv
  te_df = pd.read_csv(f"{TRIP_END_PATH}{test}.csv", header=2)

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
  te_df = te_df.rename(columns={'Level': ZONE_AXIS})
  te_df = te_df.drop(columns='Name')
  te_df = te_df.set_index(ZONE_AXIS)

  # Save to csv
  te_df.to_csv(f"{TRIP_END_PATH}{test}_parsed.csv")

  return te_df


def read_parsed_trip_end_csv(test: str) -> pd.DataFrame:
  te_df = pd.read_csv(f"{TRIP_END_PATH}{test}_parsed.csv", index_col=0)

  return te_df


def main():
  test = "gb_rail_2015"
  region = 'GB'

  # 1: Parse trip end data for test
  print(parse_trip_end_csv(test))

  # # 2: Create model using parsed trip end data
  # trip_model = TripModel(test, region, "Rail")

  # # 3: Generate trips between all origin/destination zone pairs (I, J)
  # print(trip_model.get_all_trips_I_J('Interpeak'))

  # # (Testing):
  # zone_1 = trip_model.zone_list[0]
  # zone_2 = trip_model.zone_list[1]
  # print(zone_1)
  # print(zone_2)

  # print(trip_model.get_disutility_i_j_l(zone_1, zone_2, 'Interpeak'))
  # print(trip_model.get_size_i_j_l(zone_1, zone_2))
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