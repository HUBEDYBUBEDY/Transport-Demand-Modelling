import pandas as pd
from typing import Literal

from shared import Purpose, TOTAL_PURPOSE_SPLIT, Mode
from rail import RAIL_PURPOSE_SPLIT

Sensitivity = Literal['distance_band_choice', 'attraction_type_choice', 'main_mode_choice']

def generate_sensitivity_table(sensitivity: Sensitivity, mode: Mode, purpose_split: dict[Purpose, float], precision: int):
  """Read values for sensitivity parameter from csv and calculate"""
  
  # Read existing sensitivity table
  file = f"model_data/parameters/{sensitivity}_sensitivity.csv"
  sensitivity_df = pd.read_csv(file, index_col=0)
  sensitivity_matrix = sensitivity_df.to_dict()
  overall_sensitivity_dict = {}

  # Calculate overall parameter for each distance band using weights for specific mode
  for distance_band, sensitivity_dict in sensitivity_matrix.items():
    overall_sensitivity = 0

    for purpose, sensitivity in sensitivity_dict.items():
      if('All' not in purpose):
        overall_sensitivity += purpose_split[purpose]*sensitivity
      else:
        break

    overall_sensitivity_dict[distance_band] = round(overall_sensitivity / purpose_split['All'], precision)

  # Save to csv
  sensitivity_df.loc[f'All {mode}'] = overall_sensitivity_dict
  print(sensitivity_df)
  sensitivity_df.to_csv(file)


def get_sensitivity(sensitivity: Sensitivity, mode: Mode):
  "Get sensitivity parameters weighted for given mode, from csv"

  sensitivity_df = pd.read_csv(f"model_data/parameters/{sensitivity}_sensitivity.csv", index_col=0)
  return sensitivity_df.loc[f'All {mode}'].to_dict()


def main():
  generate_sensitivity_table('distance_band_choice', 'Total', TOTAL_PURPOSE_SPLIT, 5)
  generate_sensitivity_table('distance_band_choice', 'Rail', RAIL_PURPOSE_SPLIT, 5)

  generate_sensitivity_table('attraction_type_choice', 'Total', TOTAL_PURPOSE_SPLIT, 3)
  generate_sensitivity_table('attraction_type_choice', 'Rail', RAIL_PURPOSE_SPLIT, 3)

  generate_sensitivity_table('main_mode_choice', 'Total', TOTAL_PURPOSE_SPLIT, 3)
  generate_sensitivity_table('main_mode_choice', 'Rail', RAIL_PURPOSE_SPLIT, 3)

  print(get_sensitivity('distance_band_choice', 'Rail'))
  print(get_sensitivity('main_mode_choice', 'Rail'))

if __name__ == "__main__":
  main()
