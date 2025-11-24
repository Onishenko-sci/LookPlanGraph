import json

from baselines import ReAct, SayPlan, SayPlanLite, LLMPP_cilent
from LookPlanGraph.LookPlanGraph import LookPlanGraph
from utils.generators import OpenRouterModel
from benchmarks.grasif import validate_plan, SayPlanOffice, Behaviour1K, VirtualHome
import networkx as nx
import yaml

import os

DYNAMIC_MAX_ACTIONS = 25
def preprocess_config():
    # Load yaml
    with open('config_grasif.yaml', 'r') as f:
        config_str = f.read()
    config = yaml.safe_load(config_str)
    print(config)
    # Resolve key
    if config['LLM']["open_router_key"] == None or config['LLM']["open_router_key"] == '${OPEN_ROUTER_KEY}':
        open_router_key = os.getenv("OPEN_ROUTER_KEY")
    else:
        open_router_key = config['LLM']["open_router_key"]
    # Datasets
    datasets = []
    for dataset in config['dataset']['subdatasets']:
        if dataset not in ['SayPlanOffice','VirtualHome','Behaviour1k']:
            raise ValueError(f"Unrecognized subdataset {dataset}")
        if dataset == 'SayPlanOffice':
            datasets.append(SayPlanOffice)
        if dataset == 'VirtualHome':
            datasets.append(VirtualHome)
        if dataset == 'Behaviour1k':
            datasets.append(Behaviour1K)
    config['datasets'] = datasets
    config['model'] = OpenRouterModel(config['LLM']["model_name"],open_router_key, config['LLM']["router_config"], config['LLM']["short_name"])
    # Methods
    if config['methods']['mode'] == None:
        config['methods']['mode'] = 'default'
    #run
    return config

def main():
    config = preprocess_config()
    for dataset in config['datasets']:
        dataset.get_tasks()
        for method in config['methods']['names']:
            sr, partial_success = run_method(method, dataset, config['model'], config)
            print(f"Run Sucess rate: {sr}")
            print(f"Run Partial success rate: {partial_success}")
    return 0

def run_method(method, dataset, model, config):
    if method == 'LookPlanGraph' and config['methods']['mode'] != 'default':
        save_path = f"./results/grasif/ablation/{dataset.name}-{method}-{model.short_name}.json"
    else:
        save_path = f"./results/grasif/{dataset.name}-{method}-{model.short_name}.json"
    i = 0
    total_success = 0
    partial_success = 0
    tasks = dataset.tasks
    for task in tasks:
        i+=1
        if config['run']['start_from_id'] != None and task['id'] < config['run']['start_from_id']:
            continue
        if config['run']['end_id'] != None and task['id'] > config['run']['end_id']:
            continue
        
        plan, log = run_single_task(method, task, model, config)
        success, part_success, errors = validate_plan(task["init"], task["goal"], plan, print_results=False)
        log_entry = {
            "id": task["id"],
            "success": success,
            "partial_success": part_success,
            "plan": plan,
            "len": len(plan),
            "task": task["name"],
            "log": log,
            "errors": errors,
        }

        with open(save_path,"a",) as f:
            json.dump(log_entry, f, indent=None, separators=(",", ":"))
            f.write("\n")

        print("---Task Info---")
        print(f"Id: {task['id']}. Task: {task['name']}")
        print("Task Success:", success)
        print("Task Partial sucess:", part_success)
        print("Task Errors:", errors)
        print("Task info added to", save_path)
        print("---------------")

        if log_entry["success"]:
            total_success += 1
        partial_success += part_success
    print(f"Results and logs saved in {save_path}")
    return total_success / i, partial_success / i

    
def run_single_task(method, task, model, config):
    init_g = task["init"]
    match method:
        case "SayPlan":
            planner = SayPlan(graph=init_g, llm=model)
            plan = planner.get_plan(task=task["task"])
            log = planner.log
            plan = planner.plan_in_robot_api
        case "SayPlanLite":
            planner = SayPlanLite(graph=init_g, llm=model)
            plan = planner.get_plan(task=task["task"])
            log = planner.log
        case "LLMasP" | "LLM+P" :
            llmpp = LLMPP_cilent(config['LLM']['llmpp_url'], config['LLM']['open_router_key'], model)
            plan, log = llmpp.get_plan(task["task"], init_g, method=method)
        # Dynamic planners
        case "LookPlanGraph":
            planner = LookPlanGraph(starting_graph=init_g, LLM=model, VLM=model, ablation_mode=config['methods']['mode'])
            planner.set_task(task["task"])
            plan = []
            for _ in range(DYNAMIC_MAX_ACTIONS):
                if planner.goal_reached:
                    break
                actions = planner.get_action()
                plan.extend(actions)
                # Simulate exploration
                for act, node in actions:
                    if act == "discover_objects":
                        add_objects(init_g, node, planner.memory_graph)
                        planner._reset_edges()
            log = planner.log
        case 'ReAct':
            planner = ReAct(init_g, model, model)
            planner.set_task(task['task'])
            plan = []
            for _ in range(DYNAMIC_MAX_ACTIONS):
                if planner.goal_reached:
                    break
                action, argument = planner.get_action()
                if action == 'discover_objects':
                    add_objects(init_g, argument, planner.graph)
                    planner._reset_edges()
                    error_code, feedback = planner._get_feedback('go_to', argument)
                    planner.dialogue.append({'role':'user', 'content': feedback})
                plan.append((action, argument))
            log = planner.log
            log['dialog'] = planner.dialogue
        case _:
            raise ValueError(f"Unrecognized method {method}")
    return plan, log

def add_objects(gt_graph, asset, memory_graph: nx.Graph):
    # Delete objects
    childs = _find_all_childs(memory_graph, asset, childs_type='unseen_object')
    memory_graph.remove_nodes_from(childs)
    #Add from initial graph
    new_childs = _find_all_childs(gt_graph, asset, childs_type='object')
    true_nodes = []
    for child in new_childs:
        true_nodes.append((child, gt_graph.nodes[child]))
    memory_graph.add_nodes_from(true_nodes)
    return

def _find_all_childs(graph, asset, childs_type):
    childs = []
    visited = set([asset])
    stack = [asset]
    while stack:
        node = stack.pop()
        for neighbor in graph.neighbors(node):
            if neighbor in visited:
                continue
            if graph.nodes[neighbor]['type'] not in ['unseen_object', 'object']:
                continue
            visited.add(neighbor)
            stack.append(neighbor)
            if graph.nodes[neighbor]['type'] == childs_type:
                childs.append(neighbor)
    return childs

if __name__ == "__main__":
    main()