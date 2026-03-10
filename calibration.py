import pandas as pd
from typing import Literal
from random import randint, sample, gauss, uniform
from copy import deepcopy
from math import exp, log
from argparse import ArgumentParser

from shared import Region, Peak, Mode
from tdm import TripModel
from rail import RailParams, AVERAGE_RAIL_SPEED_MPH_BASE, AVERAGE_INTERCHANGES_BASE, AVERAGE_COST_PER_MILE_BASE


CALIBRATION_PATH = "calibration_data"
RESULTS_PATH = "results"
PARAMS_PATH = "params"

Param = Literal["speed", "interchange", "cost"]

SAMPLE_START = 2006
SAMPLE_END = 2014
SAMPLE_SIZE = SAMPLE_END - SAMPLE_START
SAMPLE_LONG_START = '2006 to 2010'
SMAPLE_LONG_END = '2010 to 2014'

POPULATION_2015 = 54786300 + 5373000 + 3099100

NTS_BANDS = ['<1', '1-2', '2-5', '5-10', '10-25', '25-50', '50-100', '>100', 'All']

NTS_TOTAL = 'NTS Total'
MODEL_TOTAL = 'Model Total'
ABSOLUTE_DIFF = 'Absolute Difference'
PERCENTAGE_DIFF = 'Percentage Difference'

class RailParamsCalibration:

  speed: pd.DataFrame
  interchange: pd.DataFrame
  cost: pd.DataFrame
  params: RailParams
  log: pd.DataFrame
  inital_log: dict

  def __init__(self):
    self.speed = RailParamsCalibration.read_param("speed")
    self.interchange = RailParamsCalibration.read_param("interchange")
    self.cost = RailParamsCalibration.read_param("cost")

    self.log = pd.read_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/log.csv", index_col='Index')

  def create_params() -> None:
    pd.DataFrame.from_dict({0: AVERAGE_RAIL_SPEED_MPH_BASE}, orient='index').to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/speed_params.csv")
    pd.DataFrame.from_dict({0: AVERAGE_INTERCHANGES_BASE}, orient='index').to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/interchange_params.csv")
    pd.DataFrame.from_dict({0: AVERAGE_COST_PER_MILE_BASE}, orient='index').to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/cost_params.csv")

  def get_param_from_index(df: pd.DataFrame, index: int = -1) -> dict:
    """Get latest param by default, otherwise use specified index"""
    param = df.iloc[index].to_dict()
    return {int(key): value for key, value in param.items()}

  def get_best_log(self) -> dict:
    best_index = self.log.idxmin(numeric_only=True)['diff']
    best_log = self.log.iloc[best_index].to_dict()
    return {key: value for key, value in best_log.items()}

  def get_latest_log(self) -> dict:
    best_log = self.log.iloc[len(self.log)-1].to_dict()
    return {key: value for key, value in best_log.items()}

  def get_best_diff(self) -> float:
    return self.log['diff'].min()

  def get_best_abs_diff(self) -> float:
    return self.log['abs_diff'].min()

  def read_param(param: Param) -> pd.DataFrame:
    return pd.read_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/{param}_params.csv", index_col='Index')

  def save_param(self, param: Param) -> None:
    if (param == "speed"):
      new_values = self.params.speed
      print(f"Saving new speed: {new_values}")
      self.speed.loc[len(self.speed)] = {str(key): value for key, value in new_values.items()}
      self.speed.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/speed_params.csv")
    if (param == "interchange"):
      new_values = self.params.interchange
      print(f"Saving new interchange: {new_values}")
      self.interchange.loc[len(self.interchange)] = {str(key): value for key, value in new_values.items()}
      self.interchange.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/interchange_params.csv")
    if (param == "cost"):
      new_values = self.params.cost
      print(f"Saving new cost: {new_values}")
      self.cost.loc[len(self.cost)] = {str(key): value for key, value in new_values.items()}
      self.cost.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/cost_params.csv")

  def save_log(self, diff: float, abs_diff: float, accept: Literal['improved', 'walk', 'ignored'], temp: float, start: int, end: int) -> None:
    if (accept != 'ignored'):
      self.log.loc[len(self.log)] = {"speed": len(self.speed)-1, "interchange": len(self.interchange)-1, "cost": len(self.cost)-1, "diff": round(diff, 5), "abs_diff": abs_diff, "accept": accept, "temp": temp, "start": start, "end": end}
    else:
      self.log.loc[len(self.log)] = {"speed": -1, "interchange": -1, "cost": -1, "diff": round(diff, 5), "abs_diff": abs_diff, "accept": accept, "temp": temp, "start": start, "end": end}

    self.log.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/log.csv")

  def simulated_annealing(self, N: int = 0, resume: bool = False, cores: int = 12) -> None:
    """Start simulated annealing for given accuracy and number of iterations"""

    print("===== Initialising Simulated Annealing: =====")

    BANDS_ADJUST = 6      # Number of distance band values to adjust per iteration
    ALPHA = 0.99

    if (resume == False):
      # Initialise from best current parameters
      self.inital_log = self.get_best_log()
      T = 0.22
      START = len(self.log)
      END = len(self.log) + N - 1
    else:
      # Initialise from latest parameters, restore temperature, start, end, N values
      self.inital_log = self.get_latest_log()
      T = self.inital_log['temp'] * ALPHA
      START = self.inital_log['start']
      END = self.inital_log['end']
      N = END - START + 1

    print(self.inital_log)
    self.params = RailParams(RailParamsCalibration.get_param_from_index(self.speed, self.inital_log['speed']), RailParamsCalibration.get_param_from_index(self.interchange, self.inital_log['interchange']), RailParamsCalibration.get_param_from_index(self.cost, self.inital_log['cost']))
    print(self.params)

    prev_diff = self.inital_log['diff']
    trip_model = TripModel("gb_rail_2015", "GB", 2015, "Rail", self.params)

    while(len(self.log) <= END):
      test = f"simulated_annealing/{len(self.log)}"

      # Select random parameter and given number of distance band values in set to adjust
      param_select = randint(1,3)
      if(param_select == 1):    param: Param = "speed"
      elif(param_select == 2):  param: Param = "interchange"
      elif(param_select == 3):  param: Param = "cost"
      distance_bands = sample(range(1,14), BANDS_ADJUST)

      # Adjust distance band values by random perturbation
      old_params = deepcopy(self.params)
      for i in range(0, BANDS_ADJUST):
        if (param == "speed"):
          adjust = gauss(0, 2.5)
          self.params.speed[distance_bands[i]] = abs(self.params.speed[distance_bands[i]] + adjust)
        elif (param == "interchange"):
          adjust = gauss(0, 0.1)
          self.params.interchange[distance_bands[i]] = abs(self.params.interchange[distance_bands[i]] + adjust)
        elif (param == "cost"):
          adjust = gauss(0, 2.5)
          self.params.cost[distance_bands[i]] = abs(self.params.cost[distance_bands[i]] + adjust)

      # Run simulation and determine accuracy
      print(f"===== Simulation {len(self.log)-START+1}/{N}: =====")
      trip_model.rail.set_params(self.params)
      get_total_trips_I_L_df(trip_model, test, "Interpeak", cores)
      get_trip_difference(test)
      new_abs_diff, new_diff = get_trip_average_difference(test)
      print(f"===== Simulation {len(self.log)} complete with {new_diff}% average difference =====")

      # Probability of exploring non-improved value in random walk
      # prev_diff = 432
      # new_diff = 460
      # new_abs_diff = -1
      p = exp(-(abs(abs(new_diff) - abs(prev_diff))) / T)

      if(abs(new_diff) < abs(prev_diff)):
        # If accuracy improved, save new parameters
        print(f"Accuracy improved ({new_diff} < {prev_diff})")
        self.save_param(param)
        self.save_log(new_diff, new_abs_diff, 'improved', T, START, END)
        prev_diff = new_diff
      elif(p > uniform(0, 1)):
        # If accuracy not improved, check for random walk
        print(f"Accuracy not improved ({new_diff} > {prev_diff}), exploring with (p = {p}) in random walk")
        self.save_param(param)
        self.save_log(new_diff, new_abs_diff, 'explore', T, START, END)
        prev_diff = new_diff
      else:
        # Otherwise, restore old parameters
        print(f"Accuracy not improved ({new_diff} > {prev_diff}), restoring old parameters...")
        self.save_log(new_diff, new_abs_diff, 'ignored', T, START, END)
        self.params = deepcopy(old_params)

      T = ALPHA * T

def parse_mode_distance() -> pd.DataFrame:
  # Read trip-end data from input csv
  nts_df = pd.read_csv(f"{CALIBRATION_PATH}/nts0308_trips_mode_distance.csv")

  # Select relevant years
  start_index = nts_df.index[nts_df['Year'] == SAMPLE_START].tolist()
  start_index = start_index[0]
  end_index = nts_df.index[nts_df['Year'] == SAMPLE_END].tolist()
  end_index = end_index[len(end_index)-1]

  nts_df = nts_df.drop(nts_df.index[end_index:])
  nts_df = nts_df.drop(nts_df.index[:start_index])

  # Filter to rail only
  RAIL_ONLY = ['London Underground', 'Surface Rail']
  nts_df = nts_df[nts_df['Main mode'].isin(RAIL_ONLY)]

  # Rename columns to be more readable, remove unwanted columns
  nts_df = nts_df.drop(columns='Main mode')
  nts_df = nts_df.rename(columns={'Under 1 mile':           '<1'})
  nts_df = nts_df.rename(columns={'1 to under 2 miles':     '1-2'})
  nts_df = nts_df.rename(columns={'2 to under 5 miles':     '2-5'})
  nts_df = nts_df.rename(columns={'5 to under 10 miles':    '5-10'})
  nts_df = nts_df.rename(columns={'10 to under 25 miles':   '10-25'})
  nts_df = nts_df.rename(columns={'25 to under 50 miles':   '25-50'})
  nts_df = nts_df.rename(columns={'50 to under 100 miles':  '50-100'})
  nts_df = nts_df.rename(columns={'100 miles and over':     '>100'})
  nts_df = nts_df.rename(columns={'All lengths':            'All'})
  nts_df = nts_df.drop(columns='Unweighted sample size: trips (thousands)')

  # Calculate average total rail journeys for each distance category
  totals_row = {'Year': 'Average Total'}
  for category in NTS_BANDS:
    totals_row[category] = round(nts_df[category].sum() / SAMPLE_SIZE, 6)

  nts_df.loc[len(nts_df)] = totals_row

  # Save to csv
  nts_df.to_csv(f"{CALIBRATION_PATH}/rail_trips_distance.csv")

  return nts_df

# Not used
def parse_mode_long_distance() -> pd.DataFrame:
  # Read trip-end data from input csv
  nts_df = pd.read_csv(f"{CALIBRATION_PATH}/nts0317_trips_mode_long_distance.csv")

  # Select relevant years
  start_index = nts_df.index[nts_df['Year'] == SAMPLE_LONG_START].tolist()
  start_index = start_index[0]
  end_index = nts_df.index[nts_df['Year'] == SMAPLE_LONG_END].tolist()
  end_index = end_index[len(end_index)-1]

  nts_df = nts_df.drop(nts_df.index[end_index:])
  nts_df = nts_df.drop(nts_df.index[:start_index])

  # Filter to rail only
  RAIL_ONLY = ['Rail']
  nts_df = nts_df[nts_df['Main mode'].isin(RAIL_ONLY)]

  # Rename columns to be more readable, remove unwanted columns
  nts_df = nts_df.rename(columns={'Main mode':                    'Mode'})
  nts_df = nts_df.rename(columns={'50 to under 75 miles (%)':     '50-75'})
  nts_df = nts_df.rename(columns={'75 to under 100 miles (%)':    '75-100'})
  nts_df = nts_df.rename(columns={'100 to under 150 miles (%)':   '100-150'})
  nts_df = nts_df.rename(columns={'150 to under 250 miles (%)':   '150-250'})
  nts_df = nts_df.rename(columns={'250 to under 350 miles (%)':   '250-350'})
  nts_df = nts_df.rename(columns={'350 miles and over (%)':       '>350'})
  nts_df = nts_df.drop(columns={'All lengths (50 miles and over) (%)'})
  nts_df = nts_df.drop(columns='Unweighted sample size: trips (thousands) (number)')

  # Save to csv
  nts_df.to_csv(f"{CALIBRATION_PATH}/rail_trips_long_distance.csv")

  return nts_df

def get_nts_total_trips() -> dict[str, int]:
  """Get total yearly trips by each NTS distance band from parsed NTS data"""

  nts_df = pd.read_csv(f"{CALIBRATION_PATH}/rail_trips_distance.csv", index_col=0)

  daily_totals_row = nts_df.loc[nts_df.index[nts_df['Year'] == 'Average Total'].to_list()[0]].to_dict()
  year_totals_row = {}

  for category in NTS_BANDS:
    year_totals_row[category] = round(daily_totals_row[category] * POPULATION_2015)

  return year_totals_row

def get_total_trips_nts_bands(ntm_total_trips: dict[int, int]):
  """Convert from ntm_total_trips in NTM distance bands to NTS distance bands"""

  ntm_total_trips_nts_bands = {}
  ntm_total_trips_nts_bands['<1']     = ntm_total_trips[1]
  ntm_total_trips_nts_bands['1-2']    = ntm_total_trips[2]
  ntm_total_trips_nts_bands['2-5']    = ntm_total_trips[3] + ntm_total_trips[4]
  ntm_total_trips_nts_bands['5-10']   = ntm_total_trips[5]
  ntm_total_trips_nts_bands['10-25']  = ntm_total_trips[6] + ntm_total_trips[7]
  ntm_total_trips_nts_bands['25-50']  = ntm_total_trips[8] + ntm_total_trips[9]
  ntm_total_trips_nts_bands['50-100'] = ntm_total_trips[10]
  ntm_total_trips_nts_bands['>100']   = ntm_total_trips[11] + ntm_total_trips[12] + ntm_total_trips[13]
  ntm_total_trips_nts_bands['All']    = sum(ntm_total_trips.values())

  return ntm_total_trips_nts_bands

def get_total_trips_I_L_df(trip_model: TripModel, test: str, peak: Peak, cores: int = 10) -> pd.DataFrame:
  """Generate total yearly trips with model, create dataframe to compare with NTS"""

  # Get NTS total yearly trips by rail for each NTS distance band in 2015
  nts_total_trips = get_nts_total_trips()

  # Generate average daily trips by rail for each NTM distance band in 2015 using model
  ntm_total_trips = trip_model.get_total_trips_I_L(peak, cores)

  # Convert to NTS distance bands
  ntm_total_trips_nts_bands = get_total_trips_nts_bands(ntm_total_trips)

  # Convert to yearly trips
  for nts_band in NTS_BANDS:
    ntm_total_trips_nts_bands[nts_band] = round(ntm_total_trips_nts_bands[nts_band]*365)

  calibration_df = pd.DataFrame.from_dict({NTS_TOTAL: nts_total_trips, MODEL_TOTAL: ntm_total_trips_nts_bands}, orient='index')

  calibration_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}.csv")

  return calibration_df

def get_trip_difference(test: str) -> pd.DataFrame:
  """Get the trip differences for a given test, add to existing dataframe"""

  # Read in the existing dataframe
  calibration_df = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}.csv", index_col=0)
  calibration_dict = calibration_df.to_dict(orient='index')

  nts_totals = calibration_dict[NTS_TOTAL]
  model_totals = calibration_dict[MODEL_TOTAL]
  absolute_diffs = {}
  percentage_diffs = {}

  # Calculate the differences
  for nts_band in NTS_BANDS:
    absolute_diff = model_totals[nts_band] - nts_totals[nts_band]
    absolute_diffs[nts_band] = absolute_diff
    percentage_diffs[nts_band] = round((absolute_diff/nts_totals[nts_band]) * 100, 1)

  calibration_dict[ABSOLUTE_DIFF] = absolute_diffs
  calibration_dict[PERCENTAGE_DIFF] = percentage_diffs

  calibration_df = pd.DataFrame.from_dict(calibration_dict, orient='index')
  calibration_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}.csv")

  print(calibration_df)

def get_trip_average_difference(test: str) -> tuple[int, float]:
  # Read in the existing dataframe
  calibration_df = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}.csv", index_col=0)
  calibration_dict = calibration_df.to_dict(orient='index')

  average_absolute_diff = 0
  average_percentage_diff = 0

  for nts_band in NTS_BANDS:
    if nts_band != 'All':
      average_absolute_diff += abs(calibration_dict[ABSOLUTE_DIFF][nts_band])
      average_percentage_diff += abs(calibration_dict[PERCENTAGE_DIFF][nts_band])

  # Divide by number of NTS distance bands
  NUM_NTS_BANDS = 8
  average_absolute_diff /= NUM_NTS_BANDS
  average_percentage_diff /= NUM_NTS_BANDS

  return (average_absolute_diff, average_percentage_diff)

def get_total_trips_I_J_df(trip_model: TripModel, test: str, peak: Peak, cores: int = 10) -> pd.DataFrame:
  """Generate yearly trips between each NTEM zone pair, save to csv"""

  # Generate total yearly trips between each NTEM zone pair
  total_trips_I_J = trip_model.get_all_trips_I_J(peak, cores)

  trips_df = pd.DataFrame.from_dict(total_trips_I_J)

  trips_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/station_assignment/{test}.csv")

  return trips_df

def read_total_trips_I_J(test: str) -> pd.DataFrame:
  return pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/station_assignment/{test}.csv", index_col=0)

def extend_log(data: Literal['new', 'initial']) -> pd.DataFrame:
  if data == 'initial':
    log_name = 'initial_log'
    results_table_path = 'simulated_annealing/initial_simulated_annealing'
  else:
    log_name = 'log'
    results_table_path = 'simulated_annealing'

  # Read in existing logs
  log_path = f"{CALIBRATION_PATH}/{PARAMS_PATH}/{log_name}.csv"
  log = pd.read_csv(log_path, index_col='Index')
  additional_cols = {band: {} for band in NTS_BANDS}
  print(log)

  # For each log, read corresponding results table, save percentage difference per band
  for i in range(1,len(log)):
    row = log.loc[i]
    results_table = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{results_table_path}/{i}.csv", index_col=0)
    
    for band in NTS_BANDS:
      percent_diff = results_table.loc['Percentage Difference'][band]
      additional_cols[band][i] = percent_diff

  # Add columns for percentage difference per band
  for band in NTS_BANDS:
    log[band] = log.index.map(additional_cols[band])

  print(log)
  log.to_csv(log_path)

def get_parser() -> ArgumentParser:
  parser = ArgumentParser(
    prog="Calibrate",
    description="Run simulated annealing for a specified number of iterations, using the best existing parameter set"
  )

  parser.add_argument(
    "-N",
    default=0,
    type=int,
    help="Number of iterations"
  )
  parser.add_argument(
    "-r",
    action="store_true",
    help="Will resume current simulated annealing run if set (ignores N)"
  )
  parser.add_argument(
    "-c",
    default=12,
    type=int,
    help="Number of cores to use in multiprocessing"
  )

  return parser


def main():
  # # ===== Trip distance generation =====
  # parser = get_parser()

  # # Use command line spec, otherwise run main code
  # args = parser.parse_args()
  # if args.N != 0 or args.r == True:
  #   # Run simulated annealing for specified number of simulations
  #   rail_params_calibration = RailParamsCalibration()
  #   rail_params_calibration.simulated_annealing(args.N, args.r, args.c)
  #   return
  # else:
  #   print("Need N>0 or resume!")

  # return

  # source = "gb_rail_2015"
  # region = "GB"
  # year = 2015
  # test = "gb_rail_2015_calibration"

  # get_trip_difference("simulated_annealing/33")
  # abs_diff, diff = get_trip_average_difference("simulated_annealing/33")
  # rail_params_calibration.save_log(diff, abs_diff, "improved")

  # # Test manual set of params
  # manual_params = RailParams(speed={1: 35, 2: 40, 3: 80, 4: 30, 5: 80, 6: 40, 7: 80, 8: 70, 9: 40, 10: 80, 11: 70, 12: 90, 13: 80},interchange={1: 0.612257812783177, 2: 0.7204551803749196, 3: 1.042909878477984, 4: 0.8546672867963095, 5: 0.2303181822329196, 6: 1.1573293942178773, 7: 1.0354359985999513, 8: 0.7428163973992317, 9: 2.2817498475722764, 10: 2.0718478503946907, 11: 2.3831507150171016, 12: 2.5526211272616552, 13: 3.5653135558669797},cost={1: 80, 2: 80, 3: 30, 4: 30, 5: 40, 6: 40, 7: 45, 8: 20, 9: 35, 10: 30, 11: 15, 12: 20, 13: 5})
  # trip_model = TripModel(source, region, year, "Rail", manual_params)
  # get_total_trips_df(trip_model, "manual_test", "Interpeak")
  # get_trip_difference("manual_test")
  # abs_diff, diff = get_trip_average_difference("manual_test")
  # print(f"Average diff: {diff}, Absolute: {abs_diff}")

  # # 1: Parse the NTS trips by mode to get total for rail over whole sample
  # parse_mode_distance()

  # # 2: Get dataframe with total trips from model
  # get_total_trips_I_L_df(TripModel(source, region, year, "Rail", RailParams()), test, "Interpeak")

  # # 3: Calculate difference between NTS and model trips
  # get_trip_difference(test)

  # ===== Trip matrix generation =====
  # source = "gm_rail_2025"
  # region = "NW"
  # year = 2015
  # test = "gm_rail_2025_test_aggregated"

  # source = "gb_rail_2015"
  # region = "GB"
  # year = 2015
  # test = "gb_rail_2015_shared_pool_test"

  # # get_total_trips_I_J_df(TripModel(source, region, year, "Rail", RailParams()), test, "Interpeak", 1)

  # get_total_trips_I_L_df(TripModel(source, region, year, "Rail", RailParams()), test, "Interpeak", 1)
  # get_trip_difference(test)


  # ===== Extending logs =====
  # # Test manual set of params
  # manual_params = RailParams(speed={1: 35, 2: 40, 3: 80, 4: 30, 5: 80, 6: 40, 7: 80, 8: 70, 9: 40, 10: 80, 11: 70, 12: 90, 13: 80},interchange={1: 0.612257812783177, 2: 0.7204551803749196, 3: 1.042909878477984, 4: 0.8546672867963095, 5: 0.2303181822329196, 6: 1.1573293942178773, 7: 1.0354359985999513, 8: 0.7428163973992317, 9: 2.2817498475722764, 10: 2.0718478503946907, 11: 2.3831507150171016, 12: 2.5526211272616552, 13: 3.5653135558669797},cost={1: 80, 2: 80, 3: 30, 4: 30, 5: 40, 6: 40, 7: 45, 8: 20, 9: 35, 10: 30, 11: 15, 12: 20, 13: 5})
  # trip_model = TripModel(source, region, year, "Rail", manual_params)
  # get_total_trips_df(trip_model, "manual_test", "Interpeak")
  # get_trip_difference("manual_test")
  # abs_diff, diff = get_trip_average_difference("manual_test")
  # print(f"Average diff: {diff}, Absolute: {abs_diff}")


  extend_log('new')

if __name__ == "__main__":
  main()
