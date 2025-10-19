import pandas as pd
import shapefile as shp

# Obtained from the .dbf file for NTEM zones
SHP_FIELD_NAMES = ['Zone_ID', 'Zone_Code', 'Zone_Name', 'Local_Auth', 'Region']

class Coord:
  def __init__(self, lat, long):
    self.lat = lat
    self.long = long

class Zone:
  def __init__(self, record, shape):
    self.id = record[0]
    self.code = record[1]
    self.name = record[2]
    self.local_auth = record[3]
    self.region = record[4]

    self.shape = shape
    self.centre = self.get_centre()

  def get_centre(self):
    # Calculate area using Shoelace formula

    area = 0
    coord_diff = []

    for i in range(len(self.shape.points)):
      if (i == len(self.shape.points)-1):
        next_i = 0
      else:
        next_i = i+1

      coord_diff.append(self.shape.points[i][0] * self.shape.points[next_i][1] - self.shape.points[next_i][0] * self.shape.points[i][1])
      area += coord_diff[i]

    area /= 2

    # Calculate centre using Centroid formula

    lat = 0
    long = 0

    for i in range(len(self.shape.points)):
      if (i == len(self.shape.points)-1):
        next_i = 0
      else:
        next_i = i+1

      lat += (self.shape.points[i][0] + self.shape.points[next_i][0]) * coord_diff[i]
      long += (self.shape.points[i][1] + self.shape.points[next_i][1]) * coord_diff[i]

    lat /= 6 * area
    long /= 6 * area

    return Coord(lat, long)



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

def main():
  # print(parse_csv("trip_end_data/gm_rail_2025.csv"))

  zone_sf = shp.Reader("zone_shapefiles/NW_70_region")

  print("\nThere are " + str(len(zone_sf.shapes())) + " zones in the North West.")

  print("\nFor example:")

  print([f[0] for f in zone_sf.fields[1:]])
  print(zone_sf.record(0))

  zone_ex = zone_sf.shape(0)
  print("Has " + str(len(zone_ex.points)) + " coordinate vertices.")

  zones = {}
  centre_sf = shp.Writer('zone_centre_shapefiles/NW_centre')
  centre_sf.field('Zone_Code', 'C')

  for i in range(len(zone_sf.shapes())):
    zone = Zone(zone_sf.record(i), zone_sf.shape(i))
    zones[zone.code] = zone

    centre_sf.point(zone.centre.lat, zone.centre.long)
    centre_sf.record(zone.code)

  zone_sf.close()
  centre_sf.close()

  print(len(zones))



if __name__ == "__main__":
  main()