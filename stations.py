import pandas as pd
import shapefile as shp

from shared import Coord
from trip_end import TRIP_END_PATH, parse_entry_exit_csv

STATION_INFO_COLUMNS = ['Name', 'Entry/Exits', 'Interchanges', 'Region', 'Owner', 'x', 'y']

class Station:
  def __init__(self, data_row, coords):
      self.tlc = data_row['TLC']
      self.name = data_row['Station name']
      self.entry_exits = data_row['All tickets']    if(data_row['All tickets'] != '[z]') else 0
      self.interchanges = data_row['Interchanges']  if(data_row['Interchanges'] != '[z]') else 0
      self.region = data_row['Region']
      self.owner = data_row['Owner']

      self.centre = Coord(coords[0], coords[1])

  def to_array(self):
    return [self.name, self.entry_exits, self.interchanges, self.region, self.owner, self.centre.x, self.centre.y]

  def __repr__(self):
    return f"{self.tlc}: {self.to_array()}"

def parse_station_shapefile() -> pd.DataFrame:
  station_sf = shp.Reader(f"shapefiles/stations/uk_stations_parsed.shp")
  station_info_sf = shp.Writer(f"shapefiles/stations/uk_stations_info.shp")
  station_df = pd.read_csv(f"{TRIP_END_PATH}station/station_entry_exit_2025_parsed.csv")
  station_info_filename = f"{TRIP_END_PATH}station/station_info.csv"

  print(f"There are {len(station_sf.shapes())} stations in shapefile")

  # Prepare a new shapefile to store simple station info
  stations = []
  TLCs = []
  station_info_sf.field('tlc', 'C')
  station_info_sf.field('name', 'C')
  station_info_sf.field('entry_exits', 'N')
  station_info_sf.field('interchanges', 'N')
  station_info_sf.field('region', 'C')
  station_info_sf.field('owner', 'C')

  # Iterate through station shapefiles, retrieve coordinates, add entry/exit info if recognised
  for i in range(len(station_sf.shapes())):
    TLC = station_sf.record(i)['ref__crs']
    row_index = station_df.index[station_df['TLC'] == TLC].tolist()

    if(len(row_index) > 0):
      row = station_df.iloc[row_index[0]]
      station = Station(row, station_sf.shape(i).points[0])
      stations.append(station.to_array())
      TLCs.append(station.tlc)

      # print(station)
      station_info_sf.point(station.centre.x, station.centre.y)
      station_info_sf.record(station.tlc, station.name, station.entry_exits, station.interchanges, station.region, station.owner)
  
  station_sf.close()
  station_info_sf.close()

  print(f"Successfully recognised and processed {len(TLCs)} stations from entry/exit data")

  # Prepare dataframe with station info and coordinates, then save to csv
  station_info = pd.DataFrame(data=stations, columns=STATION_INFO_COLUMNS, index=TLCs)
  station_info = station_info.rename_axis('TLC')
  station_info.to_csv(station_info_filename)

  return station_info


def main():
  parse_station_shapefile()

if __name__ == "__main__":
  main()