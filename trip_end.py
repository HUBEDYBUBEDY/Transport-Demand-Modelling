import pandas as pd

from shared import DISTANCE_BANDS, Zone, Peak, Region, Mode, Code
from zone_info import ZONE_AXIS, get_zone_types

TRIP_END_PATH = "trip_end_data/"

WEEKDAYS_2015 = 261
SATURDAYS_2015 = 52
SUNDAYS_2015 = 52

ORIGIN_PEAK = "origin_peak"
DESTINATION_PEAK = "destination_peak"
ORIGIN_INTERPEAK = "origin_interpeak"
DESTINATION_INTERPEAK = "destination_interpeak"

def get_zone_list(region: Region, test: str) -> list[Zone]:
  te_df = read_parsed_trip_end_csv(test)
  zone_types = get_zone_types(region)
  zones = []

  for r in te_df.itertuples(index=True):
    zones.append(Zone(r.Index, zone_types[r.Index], r.Origin, r.Destination))

  return zones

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

def parse_entry_exit_csv(test: str) -> pd.DataFrame:
  # Read trip-end data from input csv
  ee_df = pd.read_csv(f"{TRIP_END_PATH}station/{test}.csv")

  # The exported format is always the same
  # so we can use specific indexes/labels to locate relevant data

  # Format with more relevant columns/index
  ee_df = ee_df.drop(columns={'Main origin or destination station','Number of journeys to or from main origin or destination station','Data source or adjustments','Estimates supplemented by local ticketing data or by retailing organisation','Quality limitations','Additional information','Station group'})

  # Remove commas
  ee_df = ee_df.replace(',','',regex=True)

  # Save to csv
  ee_df.to_csv(f"{TRIP_END_PATH}station/{test}_parsed.csv")

  return ee_df

def main():
  test = "gb_rail_2015_combined"
  region = 'GB'

  # ===== Parse trip end data for given test =====
  # print(parse_trip_end_csv(test))

  # ===== Parse station entry/exit data for given test =====
  # print(parse_entry_exit_csv("station_entry_exit_2025"))

if __name__ == "__main__":
  main()