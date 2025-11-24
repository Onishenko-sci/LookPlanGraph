from .SceneSim import *
from .SearchSim import *
from .prompt import *
import re
import json

DEFAULT_MAX_SEARCH_INTERACTIONS = 40
MAX_SEARCH_REPLAN = 3
DEFAULT_MAX_REPLANING_STEPS = 5

class SayPlanLite:
    """
    A lightweight planning class that integrates a graph-based search simulator with
    iterative replanning using a language model (LLM). It generates plans based on a given task
    and uses semantic search to extract relevant subgraphs for planning.

    Attributes:
        simulator: An instance of a search simulator operating on the given graph.
        instruction: The current task instruction.
        memory (list): A list to record visited or processed nodes.
        feedback (list): A list to store feedback messages from planning verifications.
        conversation_history (list): Conversation history for interactions with the LLM.
        plan (list): The generated plan.
        client: The API client for external operations (e.g., LLM interactions).
        model (str): The identifier of the model used for planning.
        llm: The language model function used to process chat completions.
        first_prompt (bool): Flag to indicate if the first prompt has been issued.
        first_plan_prompt (bool): Flag to indicate if the first plan prompt has been issued.
        wrong_answer_flag (bool): Flag to indicate if an incorrect answer was detected.
        log (dict): A dictionary to log instructions, graph actions, replanning attempts, and prompt count.
    """

    def __init__(self, graph, llm):
        """
        Initialize the SayPlanLite instance with the provided graph, client, model, and optional LLM function.

        Args:
            graph: The graph structure used by the search simulator.
            client: The API client for external interactions.
            model (str): The identifier for the planning model.
            llm_f (callable, optional): A function implementing the language model; defaults to _default_llm.
        """
        self.simulator = SearchSimulator(graph)
        self.relevant_graph = graph
        self.instruction = None
        self.memory = []
        self.previous_search_actions = []
        self.feedback = ''
        self.conversation_history = []
        self.plan = []

        self.llm = llm

        self.log = {
            "instruction": "",
            "graph_actions": [],
            "replan": [],
            "number_of_prompts": 0,
            "search_replans": 0,
            "tokens": 0,
        }   

    def get_plan(self, task):
        """
        Generate an executable plan based on the provided task.

        This method performs a semantic search on the graph to extract a relevant subgraph,
        then uses iterative replanning to generate executable plan.

        Args:
            task (str): The task instruction or goal for which to generate a plan.

        Returns:
            list: An executable plan if successful; otherwise, returns an empty list.
        """
        self.instruction = task
        self.log["instruction"] = task
        relevant_graph = self._semantic_search()
        self.conversation_history = []
        executable_plan = self._iterative_replanning(relevant_graph=relevant_graph)
        return executable_plan

    def _semantic_search(self, max_search_iterations=DEFAULT_MAX_SEARCH_INTERACTIONS):
        self.relevant_graph = self.simulator.collapse()
        self.log['search_replans'] = 0
        self.previous_search_actions = []
        self.feedback = ''
        place_nodes = [
            node
            for node, attr in self.simulator.visible_graph.nodes(data=True)
            if attr.get("type") == "place"
        ]

        for i in range(max_search_iterations):
            if self.log['search_replans'] > MAX_SEARCH_REPLAN:
                return self.relevant_graph
            
            action, node = self._get_graph_action()
            if action == None:
                self.log['search_replans']+=1
                continue
            if action == 'done':
                return self.relevant_graph

            node_name = f"{node[0]}-{node[1]}"
            if node not in place_nodes:
                self.log['search_replans']+=1
                self.feedback = f"Node {node_name} not a room. Expand and contract only room nodes."
                continue
            print(action, node)
            match action:
                case "expand_room":
                    if node_name in self.memory:
                        self.feedback =  f"Node {node_name} has already been expanded."
                        self.log['search_replans']+=1
                        continue
                    self.relevant_graph = self.simulator.expand(node)
                    self.memory.append(f"{node[0]}-{node[1]}")
                case "contract_room":
                    self.relevant_graph = self.simulator.contract(node)
                case _:
                    self.feedback =  f"Use only Environment API actions."
                    self.log['search_replans']+=1
                    continue
            self.previous_search_actions.append(f"{action}({node_name})")

        print("\nMax search iterations reached!")
        return self.relevant_graph

    def _answer_parcer(self, answer):
        # Parse the JSON string into a dictionary
        try:
            start_index = answer.find("{")
            end_index = answer.rfind("}")
            json_part = answer[start_index : end_index + 1]
            instruction_data = json.loads(json_part)
        except json.JSONDecodeError:
            self.feedback = "Answer with single json without comments."
            return None, None

        # Проверка на наличие 'command' и его тип
        command = instruction_data.get("command")
        if not isinstance(command, dict):
            self.feedback = "Command is missing in JSON output."
            return None, None

        command_name = command.get("command_name")
        if not isinstance(command_name, str):
            self.feedback = "Command name is missing or is not a string object."
            return None, None

        if command_name == "done":
            return command_name, None

        node_name = command.get("room")
        if not isinstance(node_name, str):
            self.feedback = "Node name is missing or is not a string object."
            return None, None

        split = node_name.split('-')
        if len(split) == 2 and split[1].isdigit():
            node_name = (split[0], int(split[1]))
        else:
            self.feedback = "Wrong node name format."
        return command_name, node_name
    
    def _generator(self, message):
        self.log["number_of_prompts"] += 1
        self.conversation_history.append(
            {"role": "user", "content": message}
        )
        answer, tokens = self.llm.conversation_answer(
            conversation=self.conversation_history,
        )
        self.log['tokens'] += tokens

        self.conversation_history.append(
            {"role": "assistant","content": answer}
        )
        return answer
    
    def _iterative_replanning(self, relevant_graph, max_iterations=DEFAULT_MAX_REPLANING_STEPS):
        for i in range(max_iterations):
            plan = self._high_level_plan(relevant_graph)
            print(plan)
            approved, sim_feedback = self._verify_plan(plan, self.simulator.graph)
            if plan == []:
                self.feedback = 'Answer with JSON containing {"chain_of_thought": [], "plan": []}. Don\'t use comments inside json.'
                continue
            if approved:
                print("Plan approved!")
                return plan
            self.feedback = sim_feedback
            print(self.feedback)
        print("\nMax replanning iterations reached!")
        return plan

    def _graph_to_str(self, graph):
        def format_node(node):
            return f"{node[0]}-{node[1]}"
        json_data = {"nodes": {"rooms": [], "assets": [], "objects": [], "agent": {}}}
        for node_name in graph.nodes():
            node = graph.nodes[node_name]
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
                
        # Convert dictionary to JSON string and remove \t and \n characters
        json_str = json.dumps(json_data)
        json_str_clean = json_str.replace('{', '\n{').replace('\"objects\":','\n\"objects\":' ).replace('\"assets\":','\n\"asset\":' ).replace('\"agent\":','\n\"agent\":' ).replace('\"unseen_objects\":','\n\"unseen_objects\":' )
        return json_str_clean

    def _graph_to_human_str(self, graph):
        def format_node(node):
            return f"{node[0]}-{node[1]}"
        
        agent = graph.nodes[("agent", 1)]
        # Building overview
        places = [format_node(node) for node, attr in graph.nodes(data=True) if attr["type"] == "place"]
        description = f"Building has the following rooms: {', '.join(places)}"
        # Agent status
        holding = agent["holding"] or "nothing"
        location = format_node(agent["location"])
        description += f"\n\nAgent are located in {location} and holding {holding}."
        # Assets
        assets = []
        for node_name in graph:
            node = graph.nodes[node_name]
            if node['type'] == 'asset':
                assets.append(f"{format_node(node_name)} in {format_node(node['place'])} in states {' '.join(node['states'])}")
        if assets:
            description+= f"\n\nGraph have followng assets:\n" + "\n".join(assets)
        
        objects = []
        for node_name in graph:
            node = graph.nodes[node_name]
            if node['type'] == 'object':
                objects.append(f"{format_node(node_name)} {node['relation'][:-3] if node_name == holding else node['relation']} {format_node(node['related_to'])} in states {' '.join(node['states'])}")
        if objects:
            description+= f"\n\nGraph have followng objects:\n" + "\n".join(objects)

        print(description)
        return description

    def _get_graph_action(self):
        # Промпт и генерация
        prompt = ""
        self.conversation_history = []
        prompt += search_prompt2 + "\n"
        prompt += "Instruction: " + self.instruction + "\n"
        prompt += "Scene Graph: " + self._graph_to_str(self.relevant_graph) + "\n"
        prev_actions = ",".join(str(act) for act in self.previous_search_actions)
        prompt += "Previous actions: " + prev_actions
        memory = ",".join(str(mem) for mem in self.memory)
        prompt += "\nDon't expand previously expanded rooms: " + memory
        prompt += "\nFeedback: " + self.feedback

        from_llm = self._generator(prompt)
        command, node = self._answer_parcer(from_llm)
        self.log["graph_actions"].append(
            {
                "answer": from_llm,
                "command": command,
                "node": node,
                "memory": self.memory
            }
        )
        return command, node

    def _high_level_plan(self, relevant_graph):
        prompt = ""
        if len(self.conversation_history) == 0:
            prompt += plan_prompt2 + "\n"
        prompt += "Instruction: " + self.instruction + "\n"
        prompt += "\nScene Graph: " + self._graph_to_str(relevant_graph) + "\n"
        prompt += "Feedback: " + str(self.feedback)

        from_llm = self._generator(prompt)
        executable_plan = self._plan_parcer(from_llm)
        self.log["replan"].append(
            {
                "answer": from_llm,
                "plan": executable_plan,
                "graph": self._graph_to_str(relevant_graph),
                "feedback": self.feedback,
            }
        )
        return executable_plan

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

    def _verify_plan(self, plan, graph):
        sim = SceneSimulator(graph)
        for action, node in plan:
            feedback = sim.action(action, node)
            if feedback:
                return False, feedback
        return True, ""
