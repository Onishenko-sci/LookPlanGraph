import json
import os
import numpy as np
import yaml

allow_any_ending = False

def main():
    config = parce_config()
    folder = config['benchmark']
    files = os.listdir(folder)
    possible_data = look_for(config)
    calculate = []
    for log in files:
        for need in possible_data:
            if allow_any_ending and log.startswith(need):
                calculate.append(log)
            elif ((need + '.json') == log):
                calculate.append(log)
    print("Found following files:")          
    print(calculate)
    print("-" * 80)
    for entyty in calculate:
        data_path = f"./{folder}/{entyty}"
        print(data_path)

        metrics = calculate_log(data_path)
        metrics_list = []
        metrics_list.append(metrics)
        if metrics_list:
            sr_values = [m["SR"] for m in metrics_list]
            app_values = [m["APP"] for m in metrics_list]
            tpa_values = [m["TPA"] for m in metrics_list if m["TPA"] != '*']

            print(f"Entity: {entyty} (Number of Experiments: {len(metrics_list)})")
            print(f"SR: {np.mean(sr_values):.3f} ± {np.std(sr_values):.3f}")
            print(f"APP: {np.mean(app_values):.3f} ± {np.std(app_values):.3f}")
            print(f"TPA: {np.mean(tpa_values):.3f} ± {np.std(tpa_values):.3f}" if tpa_values else "ASPL: *")
            print("-" * 80)
    return

def decode_json(json_path):
    log_entries = []
    with open(json_path, "r") as file:
        for line in file:
            entry = json.loads(line)
            log_entries.append(entry)
    return log_entries

def parce_config():
    with open('show_config.yaml', 'r') as f:
        config_str = f.read()
    config = yaml.safe_load(config_str)
    return config

def look_for(config):
    data = []
    for domain in config['domains']:
        for method in config['methods']:
            for model in config['models']:
                for ablation in config['ablations']:
                    if ablation:
                        data.append(f"{domain}-{method}-{ablation}-{model}")
                    else:
                        data.append(f"{domain}-{method}-{model}")
    return data

def calculate_log(file_path):
    log_entries = decode_json(file_path)

    success_count = 0
    partial_success_sum = 0
    action_count = 0
    total_tokens_per_action = 0
    total_entries = 0
    total_actions_with_sucess = 0

    for entry in log_entries:
        actions_in_entry = 0
        tokens_in_entry = 0
        total_entries += 1

        partial_success_sum += entry["partial_success"]

        if 'augmentation_tokens' in entry['log']:
            count_augmentation = True
        else:
            count_augmentation = False

        if entry["success"]:
            success_count += 1
            if 'LookPlanGraph' in file_path:
                for action in entry['log']['actions']:
                    if action['action'] not in ['discover_objects']:
                        action_count += 1
                        actions_in_entry += 1
                if count_augmentation:
                    tokens_in_entry = entry['log']['tokens'] + entry['log']['augmentation_tokens']
                else:
                    tokens_in_entry = entry['log']['tokens']
            else:
                tokens_in_entry = entry['log']['tokens'] 
                if entry['log'].get('augmentation_tokens'):
                    tokens_in_entry += entry['log']['augmentation_tokens']
                actions_in_entry = entry['len']
                action_count += actions_in_entry
            total_tokens_per_action += tokens_in_entry / actions_in_entry
            total_actions_with_sucess+=actions_in_entry

    if 'LookPlanGraph' in file_path and not count_augmentation:
        print('Tokens on augmentation in LookPlanGraph was not counted!')
    return {
        "SR": success_count / total_entries,
        "APP": partial_success_sum / total_entries,
        "TPA": total_tokens_per_action / success_count if success_count != 0 else '*'
    }

if __name__ == "__main__":
    main()