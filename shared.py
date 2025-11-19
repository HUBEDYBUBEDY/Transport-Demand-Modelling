from math import sqrt

# Multiply by value in metres to get miles
METRES_TO_MILES = 0.0006213712

# Value of Time in pence per hour, 2015 (from NTM)
VOT_COMMUTING = 1143
VOT_BUSINESS = 1859
VOT_OTHER = 522


class Coord:
  def __init__(self, x, y):
    self.x = x
    self.y = y

  def distance_to(self, coord):
    """Calculate Euclidian distance"""

    return sqrt((self.x - coord.x)**2 + (self.y - coord.y)**2)

  def __repr__(self):
    return f"({self.x}, {self.y})"


class Zone:
  def __init__(self, code, type):
    self.code = code
    self.type = type

  def __repr__(self):
    return f"{self.code}: {self.type}"


class ZoneCentred(Zone):
  def __init__(self, code, type, centre):
    Zone.__init__(self, code, type)
    self.centre = centre

  def __repr__(self):
    return f"{self.code}: {self.type} at {self.centre}"


class ZoneExtended:
  def __init__(self, record, shape):
    self.id = record[0]
    self.code = record[1]
    self.name = record[2]
    self.local_auth = record[3]
    self.region = record[4]
    self.type = 0

    self.shape = shape
    self.set_area()
    self.set_centre()

  def set_area(self):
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

  def set_centre(self):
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