from argparse import ArgumentParser

from calibration import get_total_trips_I_J_df, get_total_trips_I_L_df
from tdm import TripModel, RailParams

def get_parser() -> ArgumentParser:
  parser = ArgumentParser(
    prog="Profile",
    description="Run simulated annealing for a specified number of iterations, using the best existing parameter set"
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
    # test = "gm_rail_2025_test"

    # source = "gb_rail_2015"
    # region = "GB"
    # test = "gb_rail_2015_test"

    get_total_trips_I_L_df(TripModel(args.s, args.r, 2015, "Rail", "Interpeak", cores=args.c), args.t, args.c)
    # get_trip_difference(test)

    # get_total_trips_I_J_df(TripModel(args.s, args.r, 2015, "Rail", "Interpeak", cores=args.c), args.t, args.c)

if __name__ == "__main__":
  main()