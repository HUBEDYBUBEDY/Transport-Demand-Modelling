import pandas as pd

from zone_info import ZONE_AXIS, get_zone_types
from rail import Rail
from distance import get_matrix
from shared import Zone, Peak, Region


class TripModel:
  def __init__(self, region: Region):
    self.rail = Rail()
    self.distance_matrix = get_matrix(f"model_data/distances/distances_{region}.csv")
    self.distance_band_matrix = get_matrix(f"model_data/distances/distance_bands_{region}.csv")

  def get_disutility_i_j_l(self, origin: Zone, destination: Zone, peak: Peak) -> float:
    """Get the disutility of travel associated with each distance band (l) from the logsum of the modal disutilities
    for each zone pair and distance band (ijl). Currently only implemented for rail."""

    distance = self.distance_matrix[origin.code][destination.code]
    distance_band = self.distance_band_matrix[origin.code][destination.code]

    return self.rail.get_disutility(origin.type, destination.type, distance, distance_band, peak)


def parse_trip_end_csv(csv_file: str) -> pd.DataFrame:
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
  te_df = te_df.rename(columns={'Level': ZONE_AXIS})
  te_df = te_df.drop(columns='Name')
  te_df = te_df.set_index(ZONE_AXIS)

  # Save to csv
  te_df.to_csv(f"{csv_file}_parsed.csv")

  return te_df


def main():
  test = "gb_rail_2025"
  region = 'NW'

  # print(parse_trip_end_csv(f"trip_end_data/{test}"))

  zone_types = get_zone_types(region)

  zone_1 = Zone('E02001045', zone_types['E02001045'])
  zone_2 = Zone('E02001347', zone_types['E02001347'])

  print(zone_1)
  print(zone_2)

  trip_model = TripModel(region)
  print(trip_model.get_disutility_i_j_l(zone_1, zone_2, 'Interpeak'))

if __name__ == "__main__":
  main()