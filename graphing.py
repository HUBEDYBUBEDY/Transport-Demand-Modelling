import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from typing import Literal

from calibration import CALIBRATION_PATH, PARAMS_PATH, RESULTS_PATH

GRAPHS_PATH = "graphs"

def get_log_path(data: Literal['new', 'initial']) -> str:
  if data == 'initial':
    log_name = 'initial_log'
  else:
    log_name = 'log'

  return f"{CALIBRATION_PATH}/{PARAMS_PATH}/{log_name}.csv"

def round_to_multiple(num: int, mult: int) -> int:
  return mult * round(num / mult)

def generate_percent_diff_graph(data: Literal['new', 'initial'], start: int = -1, end: int = -1):
  log = pd.read_csv(get_log_path(data), index_col=0)
  
  if start != -1:
    log.drop(log.index[:start], inplace=True)
  if end != -1:
    log.drop(log.index[end:], inplace=True)
  log.reset_index(drop=True, inplace=True)
  log.drop(log[log['accept'] == 'ignored'].index, inplace=True)
  # print(log)

  fig, ax1 = plt.subplots(constrained_layout=True)
  fig.suptitle('Change in % Difference during Simulated Annealing', fontsize=16)
  
  line1 = ax1.plot(log['diff'], color='blue', label='% Difference')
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
  plt.savefig(f"{CALIBRATION_PATH}/{RESULTS_PATH}/{GRAPHS_PATH}/{data}_{start}_{end}_%_difference.png")

  


def main():
  generate_percent_diff_graph('new', 1, 100)

if __name__ == "__main__":
  main()