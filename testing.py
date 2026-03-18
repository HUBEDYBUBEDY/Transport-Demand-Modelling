import time
import random
import pandas as pd

from distance import Distance
from shared import Region

def compare_str_int_keys(region: Region, iterations: int):
  # Read in string matrix
  distance_matrix_str = Distance.get_distance_matrix(region)

  distance_matrix_int = {}

  # Create copy with int keys
  int_key_1 = 0
  for str_key_1 in distance_matrix_str.keys():
    int_key_2 = 0
    new_distance_dict = {}

    for str_key_2 in distance_matrix_str[str_key_1].keys():
      new_distance_dict[int_key_2] = distance_matrix_str[str_key_1][str_key_2]
      int_key_2 += 1

    distance_matrix_int[int_key_1] = new_distance_dict
    int_key_1 += 1

  str_keys = list(distance_matrix_str.keys())
  str_keys_len = len(str_keys)
  int_keys = list(distance_matrix_int.keys())
  int_keys_len = len(int_keys)

  print(f"Running {iterations} iterations for string matrix...")
  start_time = time.process_time()

  for i in range(iterations):
    value = distance_matrix_str[str_keys[random.randint(0, str_keys_len-1)]][str_keys[random.randint(0, str_keys_len-1)]]

  end_time = time.process_time()
  print(f"Completed in {end_time-start_time}")

  print(f"Running {iterations} iterations for int matrix...")
  start_time = time.process_time()

  for i in range(iterations):
    value = distance_matrix_int[int_keys[random.randint(0, int_keys_len-1)]][int_keys[random.randint(0, int_keys_len-1)]]

  end_time = time.process_time()
  print(f"Completed in {end_time-start_time}")


def main():
  # compare_str_int_keys("GB", 10000000)

  # Total trip-end productions
  gb_2015_trip_end = pd.read_csv("trip_end_data/gb_rail_2015_parsed.csv")
  print("===== Trip-end data: =====")
  print("Origin sum:", gb_2015_trip_end['Origin'].sum())
  print("Destination sum:", gb_2015_trip_end['Destination'].sum())

  # # Get sum of trip matrix results
  # gb_results_df = pd.read_csv("calibration_data/results/station_assignment/gb_rail_2015_test.csv", on_bad_lines='warn', index_col=0)
  # gb_results_df_sum = gb_results_df.sum()
  # print(gb_results_df_sum)
  # print(gb_results_df_sum.sum())

if __name__ == "__main__":
  main()