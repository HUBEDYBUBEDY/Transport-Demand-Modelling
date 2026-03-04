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


class NumpyDistance:
  zone_list: list[ZoneBase]
  code_to_matrix_index: dict[Code, int]                   # Map of zone codes to matrix indices
  matrix_index_to_list_index: dict[int, int]              # Map of matrix indices to zone list indices
  distance_matrix: list[int, list[int, int]]              # Distance between zones (i, j) using matrix index
  distance_band_matrix: list[int, list[int, int]]         # Distance band between zones (i, j) using matrix index
  ordered_band_matrix: list[int, list[int, int]]          # [i] gives indices of each destionation band, ordered by distance band from origin
  zone_db_start: list[int, int]                           # [i, db] gives start index of destinations at given distance band
  zone_db_end: list[int, int]                             # [i, db] gives end index of destinations at given distance band

  def __init__(self, region: Region, zone_list: list[ZoneBase], debug: bool = True):
    if (debug == True):
      print(f"Reading Distance matrices...")
      start = time.process_time()

    self.full_list = region == 'GB'

    # Read in csv files for distance and distance bands
    distance_df = NumpyDistance.get_distance_df(region)
    distance_band_df = NumpyDistance.get_distance_band_df(region)

    # Map codes to indices for fast array lookup
    self.code_to_matrix_index = {}
    self.matrix_index_to_list_index = {}
    for zone_index in range(len(zone_list)):
      zone = zone_list[zone_index]
      matrix_index = distance_band_df[distance_band_df['Code'] == zone.code].index[0]
      self.code_to_matrix_index[zone.code] = matrix_index
      self.matrix_index_to_list_index[matrix_index] = zone_index

    distance_df = distance_df.set_index('Code')
    distance_band_df = distance_band_df.set_index('Code')

    # Convert to numpy matrices
    self.distance_matrix = np.ndarray(distance_df.shape, dtype=np.int_)
    np.copyto(self.distance_matrix, distance_df.values)
    self.distance_band_matrix = np.ndarray(distance_band_df.shape, dtype=np.int_)
    np.copyto(self.distance_band_matrix, distance_band_df.values)

    if (debug == True):
      end = time.process_time()
      print(f"Completed reading distance matrices in: {end - start}s")

    self.zone_band_matrix = self.generate_zone_band_matrix(zone_list)

  def get_distance_df(region: Region) -> pd.DataFrame:
    return pd.read_csv(f"{DISTANCES_PATH}/distances_{region}.csv")

  def get_distance_band_df(region: Region) -> pd.DataFrame:
    return pd.read_csv(f"{DISTANCES_PATH}/distance_bands_{region}.csv")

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
    i, j = self.code_to_matrix_index[origin], self.code_to_matrix_index[destination]
    return self.distance_matrix[i][j]

  def get_band_i_j(self, origin: Code, destination: Code) -> int:
    i, j = self.code_to_matrix_index[origin], self.code_to_matrix_index[destination]
    return self.distance_band_matrix[i][j]

  def get_zones_i_l(self, origin: Code, distance_band: int) -> list[int]:
    """Get list of zone indexes at given distance band from origin"""
    return self.zone_band_matrix[origin][distance_band]

class IndexedNumpyDistance:
  zone_list: list[ZoneBase]
  matrix_index_to_list_index: dict[int, int]              # Map of matrix indices to zone list indices
  distance_matrix: list[int, list[int, int]]              # Distance between zones (i, j) using matrix index
  distance_band_matrix: list[int, list[int, int]]         # Distance band between zones (i, j) using matrix index
  ordered_band_matrix: list[int, list[int, int]]          # [i] gives indices of each destionation band, ordered by distance band from origin
  zone_db_start: list[int, int]                           # [i, db] gives start index of destinations at given distance band
  zone_db_end: list[int, int]                             # [i, db] gives end index of destinations at given distance band

  def __init__(self, region: Region, zone_list: list[ZoneBase], debug: bool = True):
    if (debug == True):
      print(f"Reading Distance matrices...")
      start = time.process_time()

    self.full_list = region == 'GB'

    # Read in csv files for distance and distance bands
    distance_df = NumpyDistance.get_distance_df(region)
    distance_band_df = NumpyDistance.get_distance_band_df(region)

    # Map codes to indices for fast array lookup
    self.matrix_index_to_list_index = {}
    for zone_index in range(len(zone_list)):
      zone = zone_list[zone_index]
      matrix_index = distance_band_df[distance_band_df['Code'] == zone.code].index[0]
      zone.set_matrix_index(matrix_index)
      self.matrix_index_to_list_index[matrix_index] = zone_index

    distance_df = distance_df.set_index('Code')
    distance_band_df = distance_band_df.set_index('Code')

    # Convert to numpy matrices
    self.distance_matrix = np.ndarray(distance_df.shape, dtype=np.int_)
    np.copyto(self.distance_matrix, distance_df.values)
    self.distance_band_matrix = np.ndarray(distance_band_df.shape, dtype=np.int_)
    np.copyto(self.distance_band_matrix, distance_band_df.values)

    if (debug == True):
      end = time.process_time()
      print(f"Completed reading distance matrices in: {end - start}s")

    # Generate ordered distance band matrix for quick lookup of zones at each distance band from origin
    self.ordered_band_matrix = np.ndarray((len(zone_list), len(zone_list)-1), dtype=np.int_)
    self.zone_db_start = np.ndarray((len(zone_list), len(DISTANCE_BANDS)), dtype=np.int_)
    self.zone_db_end = np.ndarray((len(zone_list), len(DISTANCE_BANDS)), dtype=np.int_)
    self.generate_ordered_band_matrix(zone_list)

  def get_distance_df(region: Region) -> pd.DataFrame:
    return pd.read_csv(f"{DISTANCES_PATH}/distances_{region}.csv")

  def get_distance_band_df(region: Region) -> pd.DataFrame:
    return pd.read_csv(f"{DISTANCES_PATH}/distance_bands_{region}.csv")

  def generate_ordered_band_matrix(self, zone_list: list[ZoneBase]) -> None:
    """Get a matrix giving the list of destination zones (j) at distance band (l) from origin zone (i)"""

    print(f"Calculating zone band matrix...")
    start = time.process_time()

    for origin_index in range(len(zone_list)):
      origin = zone_list[origin_index]
      destination_list = []

      for target_band in DISTANCE_BANDS:
        start_index = len(destination_list)

        for destination_index in range(len(zone_list)):
          destination = zone_list[destination_index]
          distance_band = self.get_band_i_j(origin.matrix_index, destination.matrix_index)

          if (distance_band == target_band and destination.matrix_index != origin.matrix_index):
            destination_list.append(destination_index)

        end_index = len(destination_list)
        self.zone_db_start[origin_index][target_band-1] = start_index
        self.zone_db_end[origin_index][target_band-1] = end_index

      self.ordered_band_matrix[origin_index] = destination_list

    end = time.process_time()
    print(f"Completed calculating zone band matrix in: {end - start}s")

  def get_i_j(self, origin: int, destination: int) -> int:
    # i, j = self.code_to_matrix_index[origin], self.code_to_matrix_index[destination]
    return self.distance_matrix[origin][destination]

  def get_band_i_j(self, origin: int, destination: int) -> int:
    # i, j = self.code_to_matrix_index[origin], self.code_to_matrix_index[destination]
    return self.distance_band_matrix[origin][destination]

  def get_zones_i_l(self, origin: int, distance_band: int) -> list[int]:
    """Get list of zone indexes at given distance band from origin"""
    list_index = self.matrix_index_to_list_index[origin]
    start_index = self.zone_db_start[list_index][distance_band-1]
    end_index = self.zone_db_end[list_index][distance_band-1]
    return self.ordered_band_matrix[list_index][start_index:end_index]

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

  # zone_list = get_zone_list('NW', "gm_rail_2025")
  # distance = NumpyDistance('NW', zone_list)
  # print(distance.get_i_j('E02001326', 'E02001325'))
  # print(distance.get_band_i_j('E02001326', 'E02001325'))
  # for i in distance.get_zones_i_l('E02001326', 2):
  #   print(zone_list[i])

  # distance = IndexedNumpyDistance('NW', zone_list)
  # for zone in zone_list:
    # if (zone.code == 'E02001326' or zone.code == 'E02001325'):
    #   print(f"{zone.code}: {zone.matrix_index}")
  # print(distance.get_i_j(387, 386))
  # print(distance.get_band_i_j(387, 386))
  # for i in distance.get_zones_i_l(387, 2):
  #   print(zone_list[i])

  # zone_list = get_zone_list('GB', "gb_rail_2015")
  # distance = Distance('GB', zone_list)
  # print(distance.get_i_j('E02000001','E02000002'))
  # print(distance.get_band_i_j('E02000001','E02000002'))
  # for i in distance.get_zones_i_l('E02000001', 1):
  #   print(zone_list[i])


if __name__ == "__main__":
  main()