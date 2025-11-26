from shared import Code, Zone
from distance import Distance

class Size:
  def __init__(self, zone_list: list[Zone], distance: Distance):
    self.zone_list = zone_list
    self.distance = distance

  def get_destination_weight(destination: Zone) -> int:
    """Get attractions to destination"""

    return destination.attractions

  def get_origin_weight(self, origin: Zone, target_band: int) -> int:
    """Get sum of all destination weights within given distance band from origin"""

    total_weight = 0

    for destination in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and destination.code != origin.code):
        total_weight += Size.get_destination_weight(destination)

    return total_weight

  def get_max_origin_weight(self, destination: Zone, target_band: int) -> int:
    """Get maximum origin weight within given distance band from destination"""

    max_weight = 0

    for origin in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and origin.code != destination.code):
        weight = self.get_origin_weight(origin, target_band)

        if (weight > max_weight):
          max_weight = weight

    return max_weight


