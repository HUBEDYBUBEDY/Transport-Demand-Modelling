from shared import METRES_TO_MILES, VOT_COMMUTING, VOT_BUSINESS, VOT_OTHER, Peak, Type, Purpose, read_dict


AVERAGE_RAIL_SPEED_KPH = 100  # From 60-65mph

# NO AVAILABLE DATA, use best estimate based on given table
AVERAGE_INTERCHANGES = {
  1: 0,
  2: 0.2,
  3: 0.4,
  4: 0.6,
  5: 0.8,
  6: 1,
  7: 1.33,
  8: 1.66,
  9: 2,
  10: 2.5,
  11: 3,
  12: 3.5,
  13: 4
}

# Average ticket price per mile in pence
AVERAGE_COST_PER_MILE = 25

# Using National Transport Survey trip purposes for surface rail, 2015 (NTS0409)
AVERAGE_COMMUTING = 9
AVERAGE_BUSINESS = 2
AVERAGE_PURPOSE_TOTAL = 20
AVERAGE_OTHER = AVERAGE_PURPOSE_TOTAL - AVERAGE_COMMUTING - AVERAGE_BUSINESS

# Value of time in pence per minute
VALUE_OF_TIME = (VOT_COMMUTING * AVERAGE_COMMUTING + VOT_BUSINESS * AVERAGE_BUSINESS + VOT_OTHER * AVERAGE_OTHER) / (AVERAGE_PURPOSE_TOTAL * 60)

# Proportion of trips by journey purpose for rail, from NTM Analysis
RAIL_PURPOSE_SPLIT: dict[Purpose, float] = {
  'HBW':    1.5,
  'HBEB':   0.2,
  'HBEd':   0.2,
  'HBPB':   0.4,
  'HBRec':  0.6,
  'HBHol':  0.2,
  'NHBEB':  0.1,
  'NHBO':   0.3,
  'All':    3.5,
}

class Rail:
  def __init__(self):
    self.access_egress = read_dict("model_data/rail/access_egress_times.csv")
    self.wait_peak = read_dict("model_data/rail/wait_times_peak.csv")
    self.wait_interpeak = read_dict("model_data/rail/wait_times_interpeak.csv")

  def get_ridetime(distance: float) -> float:
    """Get ridetime in minutes given a distance in metres"""

    return ((distance) / (AVERAGE_RAIL_SPEED_KPH * 1000)) * 60

  def get_access_egress(self, origin: Type, destination: Type, peak: Peak) -> int:
    """Determine access + egress time for Peak/Interpeak using known table"""

    access = self.access_egress[origin][f'Access {peak}']
    egress = self.access_egress[destination][f'Egress {peak}']

    return access + egress

  def get_wait(self, origin: Type, distance_band: int, peak: Peak) -> float:
    """Determine wait time for Peak/Interpeak using known table"""

    if (peak == 'Peak'):
      return self.wait_peak[origin][str(distance_band)]
    else:
      return self.wait_interpeak[origin][str(distance_band)]

  def get_interconnect(distance_band: int) -> float:
    """Get average interchange time"""

    # Allow for 5 minutes per interchange as in NTM
    return AVERAGE_INTERCHANGES[distance_band] * 5

  def get_time_components(self, origin: Type, destination: Type, distance: float, distance_band: int, peak: Peak) -> float:
    """Get time components as specified in NTM, using specified weights"""

    ridetime = Rail.get_ridetime(distance)
    access_egress = self.get_access_egress(origin, destination, peak)
    wait = self.get_wait(origin, distance_band, peak)
    interconnect = Rail.get_interconnect(distance_band)

    return ridetime + 2*access_egress + 2*wait + interconnect

  def get_money_costs(distance: float) -> float:
    """Get average ticket price in pence based on distance"""

    return distance * METRES_TO_MILES * AVERAGE_COST_PER_MILE

  def get_disutility(self, origin: Type, destination: Type, distance: float, distance_band: int, peak: Peak) -> float:
    """Get rail disutility in generalised minutes"""

    time_components = self.get_time_components(origin, destination, distance, distance_band, peak)
    money_costs = Rail.get_money_costs(distance)

    return time_components + money_costs/VALUE_OF_TIME


def main():
  RAIL = Rail()

  print(Rail.get_ridetime(100000))

  print(RAIL.get_access_egress(2, 3, 'Interpeak'))

  print(RAIL.get_wait(1,13,'Peak'))
  print(RAIL.get_wait(17,1,'Interpeak'))

  print(Rail.get_interconnect(3))

  print(RAIL.get_time_components(1, 1, 1000, 1, 'Peak'))

  print(Rail.get_money_costs(1609.344))

  print(VALUE_OF_TIME)

  print(RAIL.get_disutility(1, 1, 1000, 1, 'Peak'))


if __name__ == "__main__":
  main()