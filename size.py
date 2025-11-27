import time

from shared import Code, Zone, DISTANCE_BANDS
from distance import Distance

class Size:
  def __init__(self, zone_list: list[Zone], distance: Distance, debug: bool = True):
    self.zone_list = zone_list
    self.distance = distance

    if (debug == True):
      print(f"Calculating size terms for {len(self.zone_list)} zones...")
      start = time.process_time()

    self.origin_weights = self.generate_origin_weights()
    self.max_origin_weights = self.generate_max_origin_weights()

    if (debug == True):
      end = time.process_time()
      print(f"Completed in: {end - start}s")

  def get_destination_weight(destination: Zone) -> int:
    """Get attractions to destination"""

    return destination.attractions

  def generate_origin_weight(self, origin: Zone, target_band: int) -> int:
    """Generate sum of all destination weights within given distance band from origin"""

    origin_weight = 0

    for destination in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and destination.code != origin.code):
        origin_weight += Size.get_destination_weight(destination)

    return origin_weight

  def generate_origin_weights(self) -> dict[Code, dict[int, int]]:
    """Generate origin weights for all origins in set of zones under test"""

    # Initialise dict with entry for each origin/distance band combination
    origin_weights = {origin.code: {target_band: None for target_band in DISTANCE_BANDS} for origin in self.zone_list}

    # Calculate origin weights for each origin/distance band combination
    for origin in self.zone_list:
      for target_band in DISTANCE_BANDS:
        origin_weights[origin.code][target_band] = self.generate_origin_weight(origin, target_band)

    return origin_weights

  def get_origin_weight(self, origin: Zone, target_band: int) -> int:
    """Get sum of all destination weights within given distance band from origin"""

    return self.origin_weights[origin.code][target_band]

  def generate_max_origin_weight(self, destination: Zone, target_band: int) -> int:
    """Generate maximum origin weight within given distance band from destination"""

    max_origin_weight = 0

    for origin in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and origin.code != destination.code):
        weight = self.get_origin_weight(origin, target_band)

        if (weight > max_origin_weight):
          max_origin_weight = weight

    return max_origin_weight

  def generate_max_origin_weights(self) -> dict[Code, dict[int, int]]:
    """Generate max origin weights for all destinations in set of zones under test"""

    # Initialise dict with entry for each origin/distance band combination
    max_origin_weights = {destination.code: {target_band: None for target_band in DISTANCE_BANDS} for destination in self.zone_list}

    # Calculate origin weights for each origin/distance band combination
    for destination in self.zone_list:
      for target_band in DISTANCE_BANDS:
        max_origin_weights[destination.code][target_band] = self.generate_max_origin_weight(destination, target_band)

    return max_origin_weights

  def get_max_origin_weight(self, destination: Zone, target_band: int) -> int:
    """Get maximum origin weight within given distance band from destination"""

    return self.max_origin_weights[destination.code][target_band]

