import pandas as pd

from math import sqrt
from typing import Literal

# Multiply by value in metres to get miles
METRES_TO_MILES = 0.0006213712

# Value of Time in pence per hour, 2015 (from NTM)
VOT_COMMUTING = 1143
VOT_BUSINESS = 1859
VOT_OTHER = 522

# Literal type to specify if data is for Peak/Interpeak times
Peak = Literal['Peak', 'Interpeak']

# All region codes for Great Britain
Region = Literal['EAST', 'EM', 'GB', 'LON', 'NE', 'NW', 'SCOTLAND', 'SE', 'SW', 'WALES', 'WM', 'YH']

"""
  Journey Purpose codes describing:
  'HBW':    Home-Based Work
  'HBEB':   Home-Based Employers Business
  'HBEd':   Home-Based Eduaction
  'HBPB':   Home-Based Personal Business/Shopping
  'HBRec':  Home-Based Recreation/Visiting friends
  'HBHol':  Home-Based Holidays/Day trips
  'NHBEB':  Non Home-Based Employers Business
  'NHBO':   Non Home-Based Other
  'All':    All Purposes
"""
Purpose = Literal['HBW', 'HBEB', 'HBEd', 'HBPB', 'HBRec', 'HBHol', 'NHBEB', 'NHBO', 'All']

# Proportion of trips by journey purpose, from NTM Analysis
TOTAL_PURPOSE_SPLIT: dict[Purpose, float] = {
  'HBW':    18.7,
  'HBEB':   2.4,
  'HBEd':   12.3,
  'HBPB':   30.1,
  'HBRec':  21.1,
  'HBHol':  3.9,
  'NHBEB':  1.5,
  'NHBO':   10.0,
  'All':    100.0,
}

Mode = Literal['Walk', 'Cycle', 'Car', 'Bus', 'Rail', 'Total']

# Type aliases to help with method readability
Code = str
Type = int


class Coord:
  def __init__(self, x: float, y: float):
    self.x = x
    self.y = y

  def distance_to(self, coord) -> float:
    """Calculate Euclidian distance"""

    return sqrt((self.x - coord.x)**2 + (self.y - coord.y)**2)

  def __repr__(self):
    return f"({self.x}, {self.y})"


class Zone:
  def __init__(self, code: Code, type: Type):
    self.code = code
    self.type = type

  def __repr__(self):
    return f"{self.code}: {self.type}"


class ZoneCentred(Zone):
  def __init__(self, code: Code, type: Type, centre: Coord):
    Zone.__init__(self, code, type)
    self.centre = centre

  def __repr__(self):
    return f"{self.code}: {self.type} at {self.centre}"


class ZoneExtended:
  def __init__(self, record: list, shape):
    self.id = record[0]
    self.code = record[1]
    self.name = record[2]
    self.local_auth = record[3]
    self.region = record[4]
    self.type = 0

    self.shape = shape
    self.set_area()
    self.set_centre()

  def set_area(self) -> None:
    """Calculate using Shoelace formula"""

    area = 0
    coord_diff = []

    for i in range(len(self.shape.points)):
      if (i == len(self.shape.points)-1):
        next_i = 0
      else:
        next_i = i+1

      coord_diff.append(self.shape.points[i][0] * self.shape.points[next_i][1] - self.shape.points[next_i][0] * self.shape.points[i][1])
      area += coord_diff[i]

    self.coord_diff = coord_diff
    self.area = abs(area / 2)

  def set_centre(self) -> None:
    """Calculate using Centroid formula"""

    x = 0
    y = 0

    for i in range(len(self.shape.points)):
      if (i == len(self.shape.points)-1):
        next_i = 0
      else:
        next_i = i+1

      x += (self.shape.points[i][0] + self.shape.points[next_i][0]) * self.coord_diff[i]
      y += (self.shape.points[i][1] + self.shape.points[next_i][1]) * self.coord_diff[i]

    x /= 6 * self.area
    y /= 6 * self.area

    self.centre = Coord(abs(x), abs(y))

  def to_array(self):
    return [self.id, self.name, self.local_auth, self.region, self.type, self.area, self.centre.x, self.centre.y]

  def __repr__(self):
    return f"{self.code}: {self.to_array()}"


# Read generic dictionary from given file
def read_dict(file: str, orient: Literal['columns', 'index']='index') -> dict:
  """Read table from file and convert to dict"""

  df = pd.read_csv(file, index_col=0)

  if(orient == 'index'):
    return df.to_dict(columns='index')
  else:
    return df.to_dict()
