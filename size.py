import time
import pandas as pd

from shared import Code, Zone, ZoneSplit, DISTANCE_BANDS, Peak, Region, read_dict
from distance import Distance
from trip_end import get_zone_list_split


SIZE_PATH = "model_data/size"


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

class SizeSplitReader:
  origin_weights_peak: dict[Code, dict[int, int]]
  origin_weights_interpeak: dict[Code, dict[int, int]]
  max_origin_weights_peak: dict[Code, dict[int, int]]
  max_origin_weights_interpeak: dict[Code, dict[int, int]]

  def __init__(self, year: int, debug: bool = True):

    if (debug == True):
      print(f"Reading Size matrices...")
      start = time.process_time()

    self.origin_weights_peak = SizeSplitReader.get_origin_weights_matrix("Peak", year)
    self.origin_weights_interpeak = SizeSplitReader.get_origin_weights_matrix("Interpeak", year)
    self.max_origin_weights_peak = SizeSplitReader.get_max_origin_weights_matrix("Peak", year)
    self.max_origin_weights_interpeak = SizeSplitReader.get_max_origin_weights_matrix("Interpeak", year)

    if (debug == True):
      end = time.process_time()
      print(f"Completed reading size matrices in: {end - start}s")

  def get_origin_weights_matrix(peak: Peak, year: int) -> dict[Code, dict[int, int]]:
    return read_dict(f"{SIZE_PATH}/origin_weights_{peak}_{year}.csv", 'index')
  
  def get_max_origin_weights_matrix(peak: Peak, year: int) -> dict[Code, dict[int, int]]:
    return read_dict(f"{SIZE_PATH}/max_origin_weights_{peak}_{year}.csv", 'index')

  def get_origin_weight(self, origin: ZoneSplit, target_band: int, peak: Peak) -> int:
    """Get sum of all destination weights within given distance band from origin"""

    if (peak == "Peak"):
      return self.origin_weights_peak[origin.code][str(target_band)]
    else:
      return self.origin_weights_interpeak[origin.code][str(target_band)]

  def get_max_origin_weight(self, destination: ZoneSplit, target_band: int, peak: Peak) -> int:
    """Get maximum origin weight within given distance band from destination"""

    if (peak == "Peak"):
      return self.max_origin_weights_peak[destination.code][str(target_band)]
    else:
      return self.max_origin_weights_interpeak[destination.code][str(target_band)]

class SizeSplitGenerator:
  def __init__(self, test: str, region: Region, year: int, debug: bool = True):
    self.zone_list = get_zone_list_split(region, test)
    self.distance = Distance(region)

    if (debug == True):
      print(f"Calculating size terms for {len(self.zone_list)} zones...")
      start = time.process_time()

    self.generate_origin_weights(year)
    self.generate_max_origin_weights(year)

    if (debug == True):
      end = time.process_time()
      print(f"Completed in: {end - start}s")

  def get_destination_weight(destination: ZoneSplit, peak: Peak) -> int:
    """Get attractions to destination"""

    if (peak == "Peak"):
      return destination.peak_attractions
    else:
      return destination.interpeak_attractions

  def generate_origin_weight(self, origin: ZoneSplit, target_band: int, peak: Peak) -> int:
    """Generate sum of all destination weights within given distance band from origin"""

    origin_weight = 0

    for destination in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and destination.code != origin.code):
        origin_weight += SizeSplitGenerator.get_destination_weight(destination, peak)

    return origin_weight

  def generate_origin_weights(self, year: int) -> None:
    """Generate origin weights for all origins in set of zones under test"""

    length = len(self.zone_list) * len(DISTANCE_BANDS)
    count = 0
    increment = round(length / 100)
    next_print = increment

    print(f"Calculating origin weights for {length} combinations...")
    start = time.process_time()

    # Initialise dict with entry for each origin/distance band combination
    self.origin_weights_peak = {origin.code: {target_band: None for target_band in DISTANCE_BANDS} for origin in self.zone_list}
    self.origin_weights_interpeak = {origin.code: {target_band: None for target_band in DISTANCE_BANDS} for origin in self.zone_list}

    # Calculate origin weights for each origin/distance band combination
    for origin in self.zone_list:
      for target_band in DISTANCE_BANDS:
        self.origin_weights_peak[origin.code][target_band] = self.generate_origin_weight(origin, target_band, "Peak")
        self.origin_weights_interpeak[origin.code][target_band] = self.generate_origin_weight(origin, target_band, "Interpeak")

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{count}/{length} completed in {end - start}s")
          next_print += increment

    end = time.process_time()
    print(f"Completed in: {end - start}s")

    print(f"Converting and writing to csv...")
    start = time.process_time()

    peak_df = pd.DataFrame.from_dict(self.origin_weights_peak, orient='index')
    peak_df.to_csv(f"{SIZE_PATH}/origin_weights_peak_{year}.csv")
    interpeak_df = pd.DataFrame.from_dict(self.origin_weights_interpeak, orient='index')
    interpeak_df.to_csv(f"{SIZE_PATH}/origin_weights_interpeak_{year}.csv")

    end = time.process_time()
    print(f"Completed in: {end - start}s")

  def generate_max_origin_weight(self, destination: ZoneSplit, target_band: int, peak: Peak) -> int:
    """Generate maximum origin weight within given distance band from destination"""

    max_origin_weight = 0

    for origin in self.zone_list:
      distance_band = self.distance.get_band_i_j(origin.code, destination.code)

      if (distance_band == target_band and origin.code != destination.code):
        if (peak == "Peak"):
          weight = self.origin_weights_peak[origin.code][target_band]
        else:
          weight = self.origin_weights_interpeak[origin.code][target_band]

        if (weight > max_origin_weight):
          max_origin_weight = weight

    return max_origin_weight

  def generate_max_origin_weights(self, year: int) -> None:
    """Generate max origin weights for all destinations in set of zones under test"""

    length = len(self.zone_list) * len(DISTANCE_BANDS)
    count = 0
    increment = round(length / 100)
    next_print = increment

    print(f"Calculating max origin weights for {length} combinations...")
    start = time.process_time()

    # Initialise dict with entry for each origin/distance band combination
    self.max_origin_weights_peak = {destination.code: {target_band: None for target_band in DISTANCE_BANDS} for destination in self.zone_list}
    self.max_origin_weights_interpeak = {destination.code: {target_band: None for target_band in DISTANCE_BANDS} for destination in self.zone_list}

    # Calculate origin weights for each origin/distance band combination
    for destination in self.zone_list:
      for target_band in DISTANCE_BANDS:
        self.max_origin_weights_peak[destination.code][target_band] = self.generate_max_origin_weight(destination, target_band, "Peak")
        self.max_origin_weights_interpeak[destination.code][target_band] = self.generate_max_origin_weight(destination, target_band, "Interpeak")

        count += 1
        if (count == next_print):
          end = time.process_time()
          print(f"{count}/{length} completed in {end - start}s")
          next_print += increment

    end = time.process_time()
    print(f"Completed in: {end - start}s")

    print(f"Converting and writing to csv...")
    start = time.process_time()

    peak_df = pd.DataFrame.from_dict(self.max_origin_weights_peak, orient='index')
    peak_df.to_csv(f"{SIZE_PATH}/max_origin_weights_peak_{year}.csv")
    interpeak_df = pd.DataFrame.from_dict(self.max_origin_weights_interpeak, orient='index')
    interpeak_df.to_csv(f"{SIZE_PATH}/max_origin_weights_interpeak_{year}.csv")

    end = time.process_time()
    print(f"Completed in: {end - start}s")


def main():
  test = "gb_rail_2015_combined"
  region = 'GB'
  year = 2015

  # # 1: Generate size terms for given test
  # SizeSplitGenerator(test, region, year)

  # 2: Read from csv into dict
  size = SizeSplitReader(year)

  zone = ZoneSplit('E02003616', 1, 1, 1, 1, 1)
  print(size.get_origin_weight(zone, 5, "Peak"))
  print(size.get_origin_weight(zone, 5, "Interpeak"))
  print(size.get_max_origin_weight(zone, 5, "Peak"))
  print(size.get_max_origin_weight(zone, 5, "Interpeak"))

if __name__ == "__main__":
  main()