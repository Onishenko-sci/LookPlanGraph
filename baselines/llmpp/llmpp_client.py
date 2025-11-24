import requests
import networkx as nx
import json
import re

HEADER = {
    "Content-Type": "application/json"
}

class LLMPP_cilent:
    def __init__(self, url, open_router_key, model_name):
        self.url = url + '/plan'
        self.key = open_router_key
        self.llm = model_name
        try:
            requests.get(url, timeout=5)
        except requests.exceptions.ConnectionError:
            error_message = (
                f"Connection error to server at: {url}\n"
                "Please make sure the Docker container is running using the command in /llmpp directory:\n"
                "./run.sh"
            )
            raise ConnectionError(error_message)

    def get_plan(self, task, graph, method = "LLM+P"):
        if method not in ["LLM+P", "LLMasP"]:
            raise ValueError("Invalid method. Choose either 'LLM+P' or 'LLMasP'.")
        
        data = {
            "method": method,
            "model": self.llm,
            "task": task + self._graph_to_str(graph),
            "key": self.key
        }
        response = requests.post(self.url, headers=HEADER, json=data)
        log = response.json()
        raw_plan = log["plan"]
        if method == 'LLM+P':
            raw_plan = self._parce_pddl(raw_plan)
        plan = self._plan_parcer(raw_plan)
        return plan, log
    
    def _parce_pddl(self, plan):
        parced_plan = []
        plan = plan.split('\n')
        for action in plan:
            # Remove brackets and split the string by spaces
            if action == '' or action[0] != '(':
                continue
            action_string = action.strip("()")
            parts = action_string.split()
            # Extract the action, node, and target
            action = parts[0]
            node = parts[1]
            target = parts[2] if len(parts) > 2 else None  # Only add target if it exists
            if action in ['pick_up', 'turn_on', 'turn_off', 'open', 'close']:
                parced_plan.append(f"{action}({node})")
            elif action in ['put_inside', 'put_on','go_to']:
                parced_plan.append(f"{action}({target})")

        json_plan = {'plan': parced_plan}
        return json.dumps(json_plan)
    
    def _plan_parcer(self, answer):
        try:
            start_index = answer.find("{")
            end_index = answer.rfind("}")
            json_part = answer[start_index : end_index + 1]
            parsed_data = json.loads(json_part)
        except json.JSONDecodeError:
            print("Ошибка при парсинге JSON.")
            return []

        plan = parsed_data.get("plan")
        if not plan:
            print('\"Plan\" is missing or is not a JSON object.')
            return []
        if not isinstance(plan, list):
            return []
        
        parsed_plan = []

        for item in plan:
            # Use regular expression to extract the action and the argument
            match_item = re.match(r'(\w+)\(([\w-]+)\)', item)
            if match_item:
                action, argument = match_item.groups()
                split = argument.split('-')
                if len(split) == 2 and split[1].isdigit():
                    node = (split[0], int(split[1]))
                else:
                    node = (argument, 1)
                parsed_plan.append((action, node))
        return parsed_plan

    def _graph_to_str(self, graph: nx.Graph):
        json_data = {"nodes": {"rooms": [], "assets": [], "objects": [], "agent": {}}}
        for node_name in graph.nodes():
            node = graph.nodes[node_name]
            self._add_node(node_name, node, json_data)
        # Convert dictionary to JSON string and remove \t and \n characters
        json_str = json.dumps(json_data)
        json_str_clean = json_str.replace('{', '\n{').replace('\"objects\":','\n\"objects\":' ).replace('\"assets\":','\n\"asset\":' ).replace('\"agent\":','\n\"agent\":' ).replace('\"unseen_objects\":','\n\"unseen_objects\":' )
        return json_str_clean
    
    def _add_node(self, node_name, node, json_data):
        def format_node(node):
            return f"{node[0]}-{node[1]}"
        formated_name = format_node(node_name)
        if node["type"] == "place":
            json_data["nodes"]["rooms"].append({"name": formated_name})
        elif node["type"] == "asset":
            json_data["nodes"]["assets"].append(
                {
                    "name": formated_name,
                    "room": format_node(node["place"]),
                    "states": node["states"],
                    "affordances": node["affordances"],
                    "properties": node["properties"],
                }
            )
        elif node["type"] == "object":
            json_data["nodes"]["objects"].append(
                {
                    "name": formated_name,
                    "relation": node["relation"],
                    "related_to": format_node(node["related_to"]),
                    "states": node["states"],
                    "affordances": node["affordances"],
                    "properties": node["properties"],
                }
            )
        elif node["type"] == "agent":
            json_data["nodes"]["agent"] = {
                    "name": formated_name,
                    "location": format_node(node["location"]),
                    "holding":  format_node(node["holding"]) if node['holding'] else 'nothing',
                }