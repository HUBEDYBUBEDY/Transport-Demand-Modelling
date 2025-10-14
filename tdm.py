import pandas as pd
import shapefile as shp

# Obtained from the .dbf file for NTEM zones
SHP_FIELD_NAMES = ['Zone_ID', 'Zone_Code', 'Zone_Name', 'Local_Auth', 'Region']

def parse_csv(csv_file):
  # Read trip-end data from input csv
  te_df = pd.read_csv(csv_file, header=2)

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

  te_df = te_df.rename(columns={"Level": "Zone"})
  te_df = te_df.drop(columns='Name')

  return te_df

def get_centre(zone):
  lat = 0
  long = 0

  for coord in zone.points:
    lat += coord[0]
    long += coord[1]

  length = len(zone.points)

  lat = lat/length
  long = long/length

  return (lat, long)

def main():
  print("Parsed Trip End data for Greater Manchester:")
  print(parse_csv("trip_end_data/gm_rail_2025.csv"))

  zone_sf = shp.Reader("zone_shapefiles/NW_70_region")

  print("\nThere are " + str(len(zone_sf.shapes())) + " zones in the North West.")

  print("\nFor example:")

  print(zone_sf.record(0))

  zone_ex = zone_sf.shape(0)
  print("Has " + str(len(zone_ex.points)) + " coordinate vertices.")

  print("Has centre: " + str(get_centre(zone_ex)))


if __name__ == "__main__":
  main()