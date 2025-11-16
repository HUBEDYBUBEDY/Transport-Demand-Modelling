import pandas as pd


AVERAGE_RAIL_SPEED_KPH = 100  # From 60-65mph

class Rail:
  def __init__(self):
    self.access_egress = self.read_access_egress()

  # Get ridetime in minutes given a distance in metres
  def get_ridetime(distance):
    return ((distance) / (AVERAGE_RAIL_SPEED_KPH * 1000)) * 60

  # Read access and egress times from file into dict
  def read_access_egress(self):
    access_egress_df = pd.read_csv("model_data/rail/access_egress_times.csv", index_col=0)
    access_egress_dict = access_egress_df.to_dict(orient='index')

    return access_egress_dict

  # Determine access + egress time for Peak/Interpeak using known table
  def get_access_egress(self, origin, destination, peak):
    access = self.access_egress[origin][f'Access {peak}']
    egress = self.access_egress[destination][f'Egress {peak}']

    return access + egress



def main():
  RAIL = Rail()

  print(Rail.get_ridetime(100000))

  print(RAIL.get_access_egress(2, 3, 'Interpeak'))


if __name__ == "__main__":
  main()