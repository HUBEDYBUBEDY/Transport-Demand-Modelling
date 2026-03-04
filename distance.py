import pandas as pd
import time
import numpy as np

from zone_info import get_zone_info
from shared import DISTANCE_BANDS, METRES_TO_MILES, ZoneBase, ZoneCentred, Region, Code, Coord, read_dict
from trip_end import get_zone_list


DISTANCES_PATH = "model_data/distances"

class Distance:
  distance_matrix: dict[Code, dict[Code, int]]              # Distance between zones (i, j)
  distance_band_matrix: dict[Code, dict[Code, int]]         # Distance band between zones (i, j)
  zone_band_matrix: dict[Code, dict[int, list[ZoneBase]]]   # List of zones (j) at distance band (l) from (i)

  def __init__(self, region: Region, zone_list: list[ZoneBase], debug: bool = True):
    if (debug == True):
      print(f"Reading Distance matrices...")
      start = time.process_time()

    self.distance_matrix = Distance.get_distance_matrix(region)
    self.distance_band_matrix = Distance.get_distance_band_matrix(region)
    self.zone_band_matrix = self.generate_zone_band_matrix(zone_list)

    if (debug == True):
      end = time.process_time()
      print(f"Completed reading distance matrices in: {end - start}s")

  def get_distance_matrix(region: Region) -> dict[Code, dict[Code, int]]:
    return read_dict(f"{DISTANCES_PATH}/distances_{region}.csv", 'columns')

  def get_distance_band_matrix(region: Region) -> dict[Code, dict[Code, int]]:
    return read_dict(f"{DISTANCES_PATH}/distance_bands_{region}.csv", 'columns')

  def generate_zone_band_matrix(self, zone_list: list[ZoneBase]) -> dict[Code, dict[int, list[ZoneBase]]]:
    """Get a matrix giving the list of destination zones (j) at distance band (l) from origin zone (i)"""

    print(f"Calculating zone band matrix...")
    start = time.process_time()

    zone_band_matrix = {origin.code: {target_band: None for target_band in DISTANCE_BANDS} for origin in zone_list}

    for origin in zone_list:
      for target_band in DISTANCE_BANDS:
        zones_at_target_band = []

        for destination in zone_list:
          distance_band = self.get_band_i_j(origin.code, destination.code)

          if (distance_band == target_band and destination.code != origin.code):
            zones_at_target_band.append(destination)

        zone_band_matrix[origin.code][target_band] = zones_at_target_band

    end = time.process_time()
    print(f"Completed calculating zone band matrix in: {end - start}s")

    return zone_band_matrix

  def get_i_j(self, origin: Code, destination: Code) -> int:
    return self.distance_matrix[origin][destination]

  def get_band_i_j(self, origin: Code, destination: Code) -> int:
    return self.distance_band_matrix[origin][destination]

  def get_zones_i_l(self, origin: Code, distance_band: int) -> list[ZoneBase]:
    return self.zone_band_matrix[origin][distance_band]

def calculate_distance_matrix(zones: ZoneCentred, region: Region) -> dict[Code, dict[Code, int]]:
  """Get hash table matrix of distances (m) between each zone and save to file"""

  length = len(zones)
  count = 0
  increment = round(length / 100)
  next_print = increment

  print(f"Calculating distances for {length} zones...")
  start = time.process_time()

  distance_matrix = {}

  for i in zones:
    i_distances = {}

    for j in zones:
      i_j_distance = round(i.centre.distance_to(j.centre))
      i_distances[j.code] = i_j_distance

    distance_matrix[i.code] = i_distances

    count += 1
    if (count == next_print):
      end = time.process_time()
      print(f"{count}/{length} completed in {end - start}s")
      next_print += increment

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  print(f"Converting and writing to csv...")
  start = time.process_time()

  distance_df = pd.DataFrame.from_dict(distance_matrix)
  distance_df = distance_df.rename_axis('Code')
  distance_df.to_csv(f"{DISTANCES_PATH}/distances_{region}.csv")

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  return distance_matrix

def calculate_distance_band_matrix(distance_matrix: dict[Code, dict[Code, int]], region: Region) -> dict[Code, dict[Code, int]]:
  "Get hash table matrix of distance bands (1-13) between each zone and save to file"

  print(f"Calculating distance bands...")
  start = time.process_time()

  distance_band_matrix = {}

  for i in distance_matrix.keys():
    i_distance_bands = {}

    for j in distance_matrix[i].keys():
      # Convert from miles to metres
      i_j_distance_miles = distance_matrix[i][j] * METRES_TO_MILES

      # Assign distance band based on documented values
      if (i_j_distance_miles < 1):
        i_distance_bands[j] = 1
      elif (1 <= i_j_distance_miles < 2):
        i_distance_bands[j] = 2
      elif (2 <= i_j_distance_miles < 3):
        i_distance_bands[j] = 3
      elif (3 <= i_j_distance_miles < 5):
        i_distance_bands[j] = 4
      elif (5 <= i_j_distance_miles < 10):
        i_distance_bands[j] = 5
      elif (10 <= i_j_distance_miles < 15):
        i_distance_bands[j] = 6
      elif (15 <= i_j_distance_miles < 25):
        i_distance_bands[j] = 7
      elif (25 <= i_j_distance_miles < 35):
        i_distance_bands[j] = 8
      elif (35 <= i_j_distance_miles < 50):
        i_distance_bands[j] = 9
      elif (50 <= i_j_distance_miles < 100):
        i_distance_bands[j] = 10
      elif (100 <= i_j_distance_miles < 200):
        i_distance_bands[j] = 11
      elif (200 <= i_j_distance_miles < 300):
        i_distance_bands[j] = 12
      else:
        i_distance_bands[j] = 13

    distance_band_matrix[i] = i_distance_bands

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  print(f"Converting and writing to csv...")
  start = time.process_time()

  distance_bands_df = pd.DataFrame.from_dict(distance_band_matrix)
  distance_bands_df = distance_bands_df.rename_axis('Code')
  distance_bands_df.to_csv(f"{DISTANCES_PATH}/distance_bands_{region}.csv")

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  return distance_band_matrix

def main():
  region = 'NW'

  # # 1: Get zone_info and zone list for region
  # zone_info = get_zone_info(region)
  # zones = []
  # for r in zone_info.itertuples(index=False):
  #   zones.append(ZoneCentred(r.Code, r.Type, Coord(r.x, r.y)))

  # # 2: Calculate matrix of distances between them
  # distance_matrix = calculate_distance_matrix(zones, region)

  # # 3: Calculate matrix of distance bands between them
  # calculate_distance_band_matrix(distance_matrix, region)

  # 4: Read in distance/distance_band matrices and calculate zone_band_matrix
  zone_list = get_zone_list('NW', "gm_rail_2025")
  distance = Distance('NW', zone_list)
  print(distance.get_i_j('E02001326', 'E02001325'))
  print(distance.get_band_i_j('E02001326', 'E02001325'))
  print(distance.get_zones_i_l('E02001326', 2))

  # zone_list = get_zone_list('GB', "gb_rail_2015")
  # distance = Distance('GB', zone_list)
  # print(distance.get_i_j('E02000001','E02000002'))
  # print(distance.get_band_i_j('E02000001','E02000002'))
  # print(distance.get_zones_i_l('E02000001', 1))


if __name__ == "__main__":
  main()