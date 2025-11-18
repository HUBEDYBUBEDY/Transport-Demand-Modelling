import pandas as pd
import time

import zone_info as zi


METRES_TO_MILES = 0.0006213712


class Zone:
  def __init__(self, code, type, centre):
    self.code = code
    self.type = type
    self.centre = centre

  def __repr__(self):
    return f"{self.code}: {self.type} at {self.centre}"


def parse_trip_end_csv(csv_file):
  # Read trip-end data from input csv
  te_df = pd.read_csv(f"{csv_file}.csv", header=2)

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
  te_df = te_df.rename(columns={'Level':zi.ZONE_AXIS})
  te_df = te_df.drop(columns='Name')
  te_df = te_df.set_index(zi.ZONE_AXIS)

  # Save to csv
  te_df.to_csv(f"{csv_file}_parsed.csv")

  return te_df


def calculate_distance_matrix(zones, region):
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
      i_j_distance = i.centre.distance_to(j.centre)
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
  distance_df.to_csv(f"model_data/distances/distances_{region}.csv")

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  return distance_matrix


def get_distance_matrix(region):
  """Read distance matrix from csv and convert to hash table"""

  print(f"Reading distance matrix csv...")
  start = time.process_time()

  distance_df = pd.read_csv(f"model_data/distances/distances_{region}.csv", index_col=0)
  
  end = time.process_time()
  print(f"Completed in: {end - start}s")

  print(f"Converting to hash table...")
  start = time.process_time()

  distance_matrix = distance_df.to_dict()

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  return distance_matrix


def calculate_distance_band_matrix(distance_matrix, region):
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
  distance_bands_df.to_csv(f"model_data/distances/distance_bands_{region}.csv")

  end = time.process_time()
  print(f"Completed in: {end - start}s")

  return distance_band_matrix


def main():
  test = "gb_rail_2025"
  region = 'NW'

  # print(parse_trip_end_csv(f"trip_end_data/{test}"))

  # zone_info = zi.get_zone_info(region)
  # zones = []
  # for r in zone_info.itertuples(index=False):
  #   zones.append(Zone(r.Code, r.Type, zi.Coord(r.x, r.y)))

  # distance_matrix = calculate_distance_matrix(zones, region)
  distance_matrix = get_distance_matrix(region)

  distance_band_matrix = calculate_distance_band_matrix(distance_matrix, region)
  # print(distance_band_matrix)


if __name__ == "__main__":
  main()