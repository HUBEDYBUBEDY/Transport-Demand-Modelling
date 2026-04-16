import time
import pandas as pd

from shared import Code, Zone, DISTANCE_BANDS, Region, read_dict
from distance import Distance
from trip_end import get_zone_list

SIZE_PATH = "model_data/size"


class SizeReader:
  origin_weights: dict[Code, dict[int, int]]
  max_origin_weights: dict[Code, dict[int, int]]

  def __init__(self, year: int, debug: bool = True):
    if (debug == True):
      print(f"Reading Size matrices...")
      start = time.process_time()

    # Read in origin/max origin weights from csv
    self.origin_weights = SizeReader.get_origin_weights_matrix(year)
    self.max_origin_weights = SizeReader.get_max_origin_weights_matrix(year)

    # Convert to int keys for faster access
    for row in self.origin_weights.values():
      for key in list(row.keys()):
        row[int(key)] = row.pop(key)
    for row in self.max_origin_weights.values():
      for key in list(row.keys()):
        row[int(key)] = row.pop(key)

    if (debug == True):
      end = time.process_time()
      print(f"Completed reading size matrices in: {end - start}s")

  def get_origin_weights_matrix(year: int) -> dict[Code, dict[int, int]]:
    return read_dict(f"{SIZE_PATH}/origin_weights_{year}.csv", 'index')

  def get_max_origin_weights_matrix(year: int) -> dict[Code, dict[int, int]]:
    return read_dict(f"{SIZE_PATH}/max_origin_weights_{year}.csv", 'index')

  def get_origin_weight(self, origin: Zone, target_band: int) -> int:
    """Get sum of all destination weights within given distance band from origin"""

    return self.origin_weights[origin.code][target_band]

  def get_max_origin_weight(self, destination: Zone, target_band: int) -> int:
    """Get maximum origin weight within given distance band from destination"""

    return self.max_origin_weights[destination.code][target_band]

class SizeGenerator:
  def __init__(self, test: str, region: Region, year: int, debug: bool = True):
    self.zone_list = get_zone_list(region, test)
    self.distance = Distance(region, self.zone_list, debug)

    if (debug == True):
      print(f"Calculating size terms for {len(self.zone_list)} zones...")
      start = time.process_time()

    self.generate_origin_weights(year)
    self.generate_max_origin_weights(year)

    if (debug == True):
      end = time.process_time()
      print(f"Completed in: {end - start}s")

  def get_destination_weight(destination: Zone) -> int:
    """Get attractions to destination"""

    return destination.attractions

  def generate_origin_weight(self, origin: Zone, target_band: int) -> int:
    """Generate sum of all destination weights within given distance band from origin"""

    origin_weight = 0

    for destination in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and destination.code != origin.code):
        origin_weight += SizeGenerator.get_destination_weight(destination)

    return origin_weight

  def generate_origin_weights(self, year: int) -> None:
    """Generate origin weights for all origins in set of zones under test"""

    length = len(self.zone_list) * len(DISTANCE_BANDS)
    count = 0
    increment = round(length / 100)
    next_print = increment

    print(f"Calculating origin weights for {length} combinations...")
    start = time.process_time()

    # Initialise dict with entry for each origin/distance band combination
    self.origin_weights = {origin.code: {target_band: None for target_band in DISTANCE_BANDS} for origin in self.zone_list}

    # Calculate origin weights for each origin/distance band combination
    for origin in self.zone_list:
      for target_band in DISTANCE_BANDS:
        self.origin_weights[origin.code][target_band] = self.generate_origin_weight(origin, target_band)

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{count}/{length} completed in {end - start}s")
          next_print += increment

    end = time.process_time()
    print(f"Completed in: {end - start}s")

    print(f"Converting and writing to csv...")
    start = time.process_time()

    df = pd.DataFrame.from_dict(self.origin_weights, orient='index')
    df.to_csv(f"{SIZE_PATH}/origin_weights_{year}.csv")

    end = time.process_time()
    print(f"Completed in: {end - start}s")

  def generate_max_origin_weight(self, destination: Zone, target_band: int) -> int:
    """Generate maximum origin weight within given distance band from destination"""

    max_origin_weight = 0

    for origin in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and origin.code != destination.code):
        weight = self.origin_weights[origin.code][target_band]

        if (weight > max_origin_weight):
          max_origin_weight = weight

    return max_origin_weight

  def generate_max_origin_weights(self, year: int) -> None:
    """Generate max origin weights for all destinations in set of zones under test"""

    length = len(self.zone_list) * len(DISTANCE_BANDS)
    count = 0
    increment = round(length / 100)
    next_print = increment

    print(f"Calculating max origin weights for {length} combinations...")
    start = time.process_time()

    # Initialise dict with entry for each origin/distance band combination
    self.max_origin_weights = {destination.code: {target_band: None for target_band in DISTANCE_BANDS} for destination in self.zone_list}

    # Calculate origin weights for each origin/distance band combination
    for destination in self.zone_list:
      for target_band in DISTANCE_BANDS:
        self.max_origin_weights[destination.code][target_band] = self.generate_max_origin_weight(destination, target_band)

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{count}/{length} completed in {end - start}s")
          next_print += increment

    end = time.process_time()
    print(f"Completed in: {end - start}s")

    print(f"Converting and writing to csv...")
    start = time.process_time()

    df = pd.DataFrame.from_dict(self.max_origin_weights, orient='index')
    df.to_csv(f"{SIZE_PATH}/max_origin_weights_{year}.csv")

    end = time.process_time()
    print(f"Completed in: {end - start}s")

def main():
  # test = "gb_rail_2015"
  # region = 'GB'
  # year = 2015

  test = "gb_rail_2025"
  region = 'GB'
  year = 2025

  # 1: Generate size terms for given test
  SizeGenerator(test, region, year)

  # 2: Read from csv into dict
  size = SizeReader(year)
  zone = Zone('E02003616', 1, 1, 1)
  print(size.get_origin_weight(zone, 5))
  print(size.get_max_origin_weight(zone, 5))

if __name__ == "__main__":
  main()