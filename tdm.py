import pandas as pd

import zone_info as zi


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


def main():
  # print(zi.get_zone_info('GB'))

  print(parse_trip_end_csv("trip_end_data/gb_rail_2025"))

if __name__ == "__main__":
  main()