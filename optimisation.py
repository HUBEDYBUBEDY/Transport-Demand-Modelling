from argparse import ArgumentParser

from calibration import get_total_trips_I_L_df, RailParamsCalibration
from stations import get_total_trips_I_J_df
from tdm import TripModel, RailParams


def get_parser() -> ArgumentParser:
  parser = ArgumentParser(
    prog="Profile",
    description="Run the distance band or trip matrix generation model for a given source, region, cores and parameter set"
  )

  parser.add_argument(
    "-s",
    default="gm_rail_2025",
    type=str,
    help="Source trip-end file"
  )
  parser.add_argument(
    "-r",
    default="NW",
    type=str,
    help="Region"
  )
  parser.add_argument(
    "-y",
    default=2015,
    type=int,
    help="Year"
  )
  parser.add_argument(
    "-t",
    type=str,
    help="Test name"
  )
  parser.add_argument(
    "-c",
    default=10,
    type=int,
    help="Number of cores to use in multiprocessing"
  )
  parser.add_argument(
    "-p",
    default="base",
    type=str,
    help="'base' for base parameter set, 'best' for best performing parameter set from logs"
  )

  return parser

def main():
  parser = get_parser()

  args = parser.parse_args()

  if args.t == None or len(args.t) <=0:
    print("Need to specify test name with -t")
  else:
    print(f"===== Running {args.t} with {args.c} cores: =====")

    # source = "gm_rail_2025"
    # region = "NW"
    # year = 2025
    # test = "gm_rail_2025_test"

    # source = "gb_rail_2015"
    # region = "GB"
    # year = 2015
    # test = "gb_rail_2015_test"

    # source = "gb_rail_2025"
    # region = "GB"
    # year = 2025
    # test = "gb_rail_2025_best_4"

    if (args.p == 'base'):
      params = RailParams()
    elif (args.p == 'best'):
      params_cal = RailParamsCalibration()
      inital_log = params_cal.get_best_log()
      print(inital_log)
      params = RailParams(RailParamsCalibration.get_param_from_index(params_cal.speed, inital_log['speed']), RailParamsCalibration.get_param_from_index(params_cal.interchange, inital_log['interchange']), RailParamsCalibration.get_param_from_index(params_cal.cost, inital_log['cost']))

    print("Setting params to:")
    print(params)

    # get_total_trips_I_L_df(TripModel(args.s, args.r, args.y, "Rail", "Interpeak", rail_params=params, cores=args.c), args.t, args.c)
    # get_trip_difference(test)

    get_total_trips_I_J_df(TripModel(args.s, args.r, args.y, "Rail", "Interpeak", rail_params=params, cores=args.c), args.t, args.c)

if __name__ == "__main__":
  main()