import pandas as pd
from typing import Literal

from shared import Region, Peak, Mode
from tdm import TripModel, TripModelSplit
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

  def __init__(self):
    self.speed = RailParamsCalibration.read_param("speed")
    self.interchange = RailParamsCalibration.read_param("interchange")
    self.cost = RailParamsCalibration.read_param("cost")

    self.params = RailParams(RailParamsCalibration.get_latest(self.speed), RailParamsCalibration.get_latest(self.interchange), RailParamsCalibration.get_latest(self.cost))
    print(self.params)

  def create_params() -> None:
    pd.DataFrame.from_dict({0: AVERAGE_RAIL_SPEED_MPH_BASE}, orient='index').to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/speed_params.csv")
    pd.DataFrame.from_dict({0: AVERAGE_INTERCHANGES_BASE}, orient='index').to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/interchange_params.csv")
    pd.DataFrame.from_dict({0: AVERAGE_COST_PER_MILE_BASE}, orient='index').to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/cost_params.csv")

  def get_latest(df: pd.DataFrame) -> dict:
    latest = df.iloc[-1].to_dict()
    return {int(key): value for key, value in latest.items()}

  def read_param(param: Param) -> pd.DataFrame:
    return pd.read_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/{param}_params.csv", index_col='Index')

  def save_param(self, param: Param, new_values: dict[int, int | float]) -> None:
    print(f"Saving new {param}: {new_values}...")
    new_values_str_key = {str(key): value for key, value in new_values.items()}

    if (param == "speed"):
      self.params.speed = new_values
      self.speed.loc[len(self.speed)] = new_values_str_key
      self.speed.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/speed_params.csv")
    if (param == "interchange"):
      self.params.interchange = new_values
      self.interchange.loc[len(self.interchange)] = new_values_str_key
      self.interchange.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/interchange_params.csv")
    if (param == "cost"):
      self.params.cost = new_values
      self.cost.loc[len(self.cost)] = new_values_str_key
      self.cost.to_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/cost_params.csv")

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

def get_total_trips_df(source: str, test: str, region: Region, year: int, mode: Mode, peak: Peak, params: RailParams  = RailParams()) -> pd.DataFrame:
  """Generate total yearly trips with model, create dataframe to compare with NTS"""

  # Get NTS total yearly trips by rail for each NTS distance band in 2015
  nts_total_trips = get_nts_total_trips()

  # Generate average daily trips by rail for each NTM distance band in 2015 using model
  trip_model = TripModel(source, region, year, mode, params)
  ntm_total_trips = trip_model.get_total_trips_I_L(peak)

  # Convert to NTS distance bands
  ntm_total_trips_nts_bands = get_total_trips_nts_bands(ntm_total_trips)

  # Convert to yearly trips
  for nts_band in NTS_BANDS:
    ntm_total_trips_nts_bands[nts_band] = round(ntm_total_trips_nts_bands[nts_band]*365)

  calibration_df = pd.DataFrame.from_dict({NTS_TOTAL: nts_total_trips, MODEL_TOTAL: ntm_total_trips_nts_bands}, orient='index')

  calibration_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}_calibration.csv")

  return calibration_df

def get_total_yearly_trips_df(source: str, test: str, region: Region, year: int, mode: Mode) -> pd.DataFrame:
  # Get NTS total yearly trips by rail for each NTS distance band in 2015
  nts_total_trips = get_nts_total_trips()

  # Generate average yearly trips by rail for each NTM distance band using model
  trip_model = TripModelSplit(source, region, year, mode)
  ntm_total_trips = trip_model.get_total_trips_I_L()

  # Convert to NTS distance bands
  ntm_total_trips_nts_bands = get_total_trips_nts_bands(ntm_total_trips)

  calibration_df = pd.DataFrame.from_dict({NTS_TOTAL: nts_total_trips, MODEL_TOTAL: ntm_total_trips_nts_bands}, orient='index')

  calibration_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}_calibration.csv")

  return calibration_df

def get_trip_difference(test: str) -> pd.DataFrame:
  """Get the trip differences for a given test, add to existing dataframe"""

  # Read in the existing dataframe
  calibration_df = pd.read_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}_calibration.csv", index_col=0)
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
  calibration_df.to_csv(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{test}_calibration.csv")

  print(calibration_df)

def main():
  source = "gb_rail_2015"
  region = "GB"
  year = 2015
  test = "params_test"

  # # 1: Parse the NTS trips by mode to get total for rail over whole sample
  # parse_mode_distance()

  rail_params_calibration = RailParamsCalibration()

  # # 2: Get dataframe with total trips from model
  # get_total_trips_df(source, test, region, year, "Rail", "Interpeak")
  # # get_total_yearly_trips_df(source, region, year, "Rail")

  # # 3: Calculate difference between NTS and model trips
  # get_trip_difference(test)

if __name__ == "__main__":
  main()
