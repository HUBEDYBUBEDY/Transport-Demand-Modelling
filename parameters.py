from shared import read_dict, Purpose, TOTAL_PURPOSE_SPLIT

def generate_sensitivity_table(sensitivity_parameter: str, purpose_split: dict[Purpose, float]):
  sensitivity_matrix = read_dict(f"model_data/parameters/{sensitivity_parameter}_sensitivity_purpose_split.csv")

def main():
  generate_sensitivity_table("main_mode_choice_sensitivity", TOTAL_PURPOSE_SPLIT)

if __name__ == "__main__":
  main()
