import pandas as pd
from typing import Literal

from shared import Purpose, TOTAL_PURPOSE_SPLIT, Mode
from rail import RAIL_PURPOSE_SPLIT

SensitivityType = Literal['distance_band_choice', 'attraction_type_choice', 'main_mode_choice']

def generate_sensitivity_table(sensitivity: SensitivityType, mode: Mode, purpose_split: dict[Purpose, float], precision: int):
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


class Sensitivity:
  def __init__(self, mode: Mode):
    self.D = Sensitivity.get_sensitivity('distance_band_choice', mode)['all']
    self.A = Sensitivity.get_sensitivity('attraction_type_choice', mode)
    self.M = Sensitivity.get_sensitivity('main_mode_choice', mode)

  def get_sensitivity(sensitivity: SensitivityType, mode: Mode):
    "Get sensitivity parameters weighted for given mode, from csv"

    sensitivity_df = pd.read_csv(f"model_data/parameters/{sensitivity}_sensitivity.csv", index_col=0)
    sensitivity_dict = sensitivity_df.loc[f'All {mode}'].to_dict()
    
    if (sensitivity == 'distance_band_choice'):
      return sensitivity_dict
    else:
      return {int(key): value for key, value in sensitivity_dict.items()}


def main():
  # # 1: generate sensitivity tables for all types/modes
  # generate_sensitivity_table('distance_band_choice', 'Total', TOTAL_PURPOSE_SPLIT, 5)
  # generate_sensitivity_table('distance_band_choice', 'Rail', RAIL_PURPOSE_SPLIT, 5)

  # generate_sensitivity_table('attraction_type_choice', 'Total', TOTAL_PURPOSE_SPLIT, 3)
  # generate_sensitivity_table('attraction_type_choice', 'Rail', RAIL_PURPOSE_SPLIT, 3)

  # generate_sensitivity_table('main_mode_choice', 'Total', TOTAL_PURPOSE_SPLIT, 3)
  # generate_sensitivity_table('main_mode_choice', 'Rail', RAIL_PURPOSE_SPLIT, 3)

  # 2: Read tables into sensitivity class
  sensitivity = Sensitivity('Rail')
  print(sensitivity.D)
  print(sensitivity.A)
  print(sensitivity.M)



if __name__ == "__main__":
  main()
