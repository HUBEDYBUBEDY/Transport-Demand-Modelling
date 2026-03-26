import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from typing import Literal
from argparse import ArgumentParser

from calibration import CALIBRATION_PATH, PARAMS_PATH, RESULTS_PATH, NTS_BANDS, DB_INITIAL_LOG_NAME, DB_LOG_NAME
from shared import DISTANCE_BANDS, DISTANCE_BANDS_TO_NAME

GRAPHS_PATH = "graphs"
DISTANCE_BAND_MODEL_PATH = "distance_band_model"
STATION_ASSIGNMENT_PATH = "station_assignment"

Source = Literal['initial_d', 'distance', 'station']

def get_log_path(source: Source) -> str:
  if source == 'initial_d':
    log_name = DB_INITIAL_LOG_NAME
  elif source == 'distance':
    log_name = DB_LOG_NAME
  elif source == 'station':
    log_name = 'station_assignment_log'

  return f"{CALIBRATION_PATH}/{PARAMS_PATH}/{log_name}.csv"

def round_to_multiple(num: int, mult: int) -> int:
  return mult * round(num / mult)

def read_log(source: Source, start: int, end: int):
  log = pd.read_csv(get_log_path(source), index_col=0)

  if start != -1:
    log.drop(log.index[:start], inplace=True)

  if end != -1:
    log.drop(log.index[(end-start+1):], inplace=True)

  return log

def generate_percent_diff_graph(source: Source, start: int = -1, end: int = -1):
  print(f"Generating {source} % diff graph from {start} to {end}...")

  log = read_log(source, start, end)
  log.reset_index(drop=True, inplace=True)
  log.drop(log[log['accept'] == 'ignored'].index, inplace=True)

  fig, ax1 = plt.subplots()
  fig.suptitle('Change in % Difference during Simulated Annealing', fontsize=16)

  if source == 'station':
    diff = 'av_diff'
    path = STATION_ASSIGNMENT_PATH
  else:
    diff = 'diff'
    path = DISTANCE_BAND_MODEL_PATH

  line1 = ax1.plot(log[diff], color='blue', label='% Difference')
  ax1.set_xlabel('Iteration')
  ax1.set_ylabel('% Difference (absolute average)')
  ax1.tick_params(axis='y', labelcolor='blue')
  # ax1.set_xticks(np.arange(0,end-start+2,10))
  ax1.set_zorder(2)
  ax1.patch.set_visible(False)

  ax2 = ax1.twinx()
  line2 = ax2.plot(log['temp'], color='green', label='Temperature (T)')
  ax2.set_ylabel('Temperature (T)')
  ax2.set_ylim(0, 0.25)
  ax2.tick_params(axis='y', labelcolor='green')
  ax2.set_zorder(1)

  lines = line1 + line2
  labels = [l.get_label() for l in lines]
  plt.legend(lines, labels, loc='lower left')
  plt.tight_layout()
  plt.savefig(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{GRAPHS_PATH}/{path}/{source}_{start}_{end}_%_difference.png")

def generate_split_percent_diff_graph(source: Source, start: int = -1, end: int = -1):
  print(f"Generating % diff graph from {start} to {end} split by distance band...")

  log = read_log(source, start, end)
  log.reset_index(drop=True, inplace=True)
  log.drop(log[log['accept'] == 'ignored'].index, inplace=True)

  fig, ax = plt.subplots()
  fig.suptitle('Change in % Difference Across Distance Bands', fontsize=16)

  for i in range(0, len(NTS_BANDS)-1):
    scale = i/(len(NTS_BANDS)-2)
    colour = (1-scale, 0, scale)
    band = NTS_BANDS[i]
    ax.plot(log[band], label = band, color=colour)
  ax.set_xlabel('Iteration')
  ax.set_ylabel(f'% Difference')

  ax.plot(log['diff'], color='green', label='average')

  handles, labels = ax.get_legend_handles_labels()
  plt.legend(handles[::-1], labels[::-1], loc='upper left', bbox_to_anchor=(1, 1))
  plt.tight_layout()
  plt.savefig(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{GRAPHS_PATH}/distance_band_model/{source}_{start}_{end}_split_%_difference.png")

def generate_param_graph(param: Literal["speed", "interchange", "cost", "n", "d"], source: Source, start: int = -1, end: int = -1):
  print(f"Generating {param} graph from {start} to {end}...")

  log = read_log(source, start, end)
  log.drop(log[log['accept'] == 'ignored'].index, inplace=True)

  fig, ax = plt.subplots()
  fig.suptitle(f'Change in {param} during Simulated Annealing', fontsize=16)

  if source != 'station':
    path = DISTANCE_BAND_MODEL_PATH
    params = pd.read_csv(f"{CALIBRATION_PATH}/{PARAMS_PATH}/{param}_params.csv")
    params.rename(columns={'Index': param}, inplace=True)

    log = log.reset_index().merge(params, on=param, how='inner').set_index('Index')

    for band in DISTANCE_BANDS:
      scale = (band-1)/(len(DISTANCE_BANDS)-1)
      colour = (1-scale, 0, scale)
      ax.plot(log[str(band)], label = DISTANCE_BANDS_TO_NAME[band], color=colour)
    ax.set_xlabel('Iteration')
    ax.set_ylabel(f'{param}')

    handles, labels = ax.get_legend_handles_labels()
    plt.legend(handles[::-1], labels[::-1], loc='upper left', bbox_to_anchor=(1, 1))
  else:
    path = STATION_ASSIGNMENT_PATH
    if param == "n":
      colour = (1, 0, 0)
    elif param == "d":
      colour = (1, 0, 1)
    ax.plot(log[param], label=param, color=colour)
    ax.set_xlabel('Iteration')
    ax.set_ylabel(f'{param}')

  plt.tight_layout()
  plt.savefig(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{GRAPHS_PATH}/{path}/{source}_{start}_{end}_{param}.png")

def get_parser() -> ArgumentParser:
  parser = ArgumentParser(
    prog="Graphing",
    description="Generate graphs based on simulated annealing log source"
  )

  parser.add_argument(
    "-t",
    default='d_diff',
    type=str,
    help="Type of graph from:" \
    "\n'd_diff' for % diff in distance band model" \
    "\n'd_split_diff' for % diff split over distance bands" \
    "\n'speed' for speed parameter over each distance band" \
    "\n'interchange' for interchange parameter over each distance band" \
    "\n'cost' for cost parameter over each distance band"
    "\n's_diff' for % diff in station assignment model" \
  )
  parser.add_argument(
    "-s",
    default=-1,
    type=int,
    help="Start index"
  )
  parser.add_argument(
    "-e",
    default=-1,
    type=int,
    help="end index"
  )

  return parser


def main():
  # ===== Trip distance generation =====
  parser = get_parser()

  # Use command line spec
  args = parser.parse_args()
  if args.t == 'd_diff':
    generate_percent_diff_graph('distance', args.s, args.e)
  elif args.t == 'd_split_diff':
    generate_split_percent_diff_graph('distance', args.s, args.e)
  elif args.t == 's_diff':
    generate_percent_diff_graph('station', args.s, args.e)
  elif args.t == 'cost' or args.t == 'interchange' or args.t == 'speed':
    generate_param_graph(args.t, 'distance', args.s, args.e)
  elif args.t == 'n' or args.t == 'd':
    generate_param_graph(args.t, 'station', args.s, args.e)


if __name__ == "__main__":
  main()