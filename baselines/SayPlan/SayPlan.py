
from .SceneSim import *
from .SearchSim import *
from .prompt import *
import re
import json
MAX_SEARCH_ACTIONS = 40
MAX_SEARCH_REPLAN = 0
MAX_REPLANING = 5

class SayPlan:
    """
    A planning agent that uses a graph-based simulator to generate and verify plans
    based on a given task instruction.

    Attributes:
        simulator (SearchSimulator): An instance of SearchSimulator operating on the provided graph.
        relevant_graph: The collapsed (simplified) graph used for planning.
        instruction: The current task instruction.
        memory (list): A list storing visited node identifiers.
        feedback (list): A list collecting feedback during planning.
        conversation_history (list): Stores the conversation history (if applicable).
        client: The LLM client instance.
        model: The LLM used for planning.
        llm: The language model function to generate or process text (defaults to _default_llm).
        first_prompt (bool): Flag to indicate if the first prompt has been issued.
        log (dict): Logging dictionary for actions, replan interactions, and prompt counts.
    """
    def __init__(self, graph, llm):
        """
        Initialize the SayPlan instance.

        Args:
            graph: The graph structure to be used by the SearchSimulator.
            client: The LLM client instance.
            model: The LLM used for planning.
            llm_f (optional): A language model function; if not provided, defaults to _default_llm.
        """
        self.simulator = SearchSimulator(graph)
        self.relevant_graph = self.simulator.collapse()
        self.instruction = None
        self.memory = []
        self.feedback = ''
        self.plan_in_robot_api = []
        self.llm = llm
        self.conversation_history = []
        self.log = {'instruction':'','actions': [], 'inner_plan':[], "interactions":0, 'replan_interactions': 0, 'search_replans':0, 'tokens': 0 }

    def get_plan(self, task):
        """
        Generate an executable plan based on the provided task instruction.

        This method uses an iterative approach to:
          1. Generate an action (e.g., expand or contract a node, or verify a plan).
          2. Modify the current graph based on the action.
          3. If the action is to verify a plan, check if the plan is executable and approved.
          4. Return the executable plan once approved or return an empty list if planning fails.

        Args:
            task: The task instruction or goal for which a plan is needed.

        Returns:
            list: An executable plan if successful; otherwise, an empty list.
        """
        self.instruction = task
        self.log['instruction'] = task
        self.log['interactions'] = 0
        self.log['search_replans'] = 0
        self.log['replan_interactions'] = 0

        relevant_graph = self.simulator.collapse()
        available_nodes =  [node for node, attr in self.simulator.visible_graph.nodes(data=True) if attr.get('type') == 'place']
        for i in range(MAX_SEARCH_ACTIONS):
            self.log['interactions']+=1
            #self.conversation_history = []
            if self.log['search_replans'] > MAX_SEARCH_REPLAN:
                plan = self._iterative_replaning(plan)
                self.log['inner_plan'] = plan
                return plan
            action, node, plan = self._get_action(relevant_graph)
            print(action,node,plan)
            if node != '' and node not in available_nodes:
                self.log['search_replans']+=1
                self.feedback = f'Choose only room nodes to expand or contract.'
                continue
            
            node_name = node[0]+'-'+str(node[1])
            match action:
                case 'expand_node':
                    if node_name in self.memory:
                        self.log['search_replans']+=1
                        self.feedback = f'Don\'t expand {node_name}. It already expanded.'
                        continue
                    relevant_graph = self.simulator.expand(node)
                    self.memory.append(node_name)
                    self.feedback = ''
                case 'contract_node':
                    relevant_graph = self.simulator.contract(node)
                    self.feedback = ''
                case 'verify_plan':
                    plan = self._iterative_replaning(plan)
                    self.log['inner_plan'] = plan
                    return plan
                case _:
                    self.feedback += f'Use only environment API commands.'
                    if len(plan)>1:
                        plan = self._iterative_replaning(plan)
                        self.log['inner_plan'] = plan
                        return plan
                    else:
                        self.log['search_replans']+=1
        print("Max actions iterations reached")
        return []

    def _verify_plan(self, plan):
        executable_plan = self._path_planner(plan, self.simulator.graph)
        approved, comment = self._simulate_plan(executable_plan, self.simulator.graph)
        if len(plan)>0 and approved:
            return True, executable_plan
        self.log['replan_interactions']+=1
        self.feedback = comment
        return False, []

    def _iterative_replaning(self, plan):
        for _ in range(MAX_REPLANING):
            print('plan =', plan)
            approved, plan = self._verify_plan(plan)
            if approved:
                return plan
            else:
                _,_, plan = self._get_action(self.simulator.visible_graph, print_graph=False)

        return plan

    def _get_action(self, graph, print_graph=True):
        # Промпт и генерация
        prompt=""
        if len(self.conversation_history)==0:
            prompt += full_prompt + '\n'
        prompt += 'Instruction: ' + self.instruction + '\n'
        if print_graph:
            prompt += '3D Scene Graph: ' + self._graph_to_str(graph) + '\n'
            prompt += 'Memory: ' + str(self.memory) + '\n'
        prompt += 'Feedback: ' + str(self.feedback) + '\n'
        answer = self._generator(prompt)
        command, node, plan = self._answer_parcer(answer)
        prompt_log = {
            'answer': answer,
            'command': command,
            'node': node,
            'plan': plan,
            'memory': self.memory,
            'feedback': self.feedback,
        }
        self.log['actions'].append(prompt_log)
        return command, node, plan

    def _answer_parcer(self, answer):
        start_index = answer.find('{')
        end_index = answer.rfind('}')
        json_part = answer[start_index:end_index+1]

        try:
            # Parse the JSON string into a dictionary
            instruction_data = json.loads(json_part)
        except json.JSONDecodeError:
            self.feedback = "Incorrect JSON structure. Do not include comments. Respond with a single, properly formatted JSON object."
            print(f"Wrong structured json:\n{json_part}")
            return '', '', []

        # Проверка на наличие 'command' и его тип
        command = instruction_data.get("command")
        if not isinstance(command, dict):
            self.feedback = "Command is missing or is not a JSON object."
            print(f"Wrong command: {command}")
            return '','',[]
        
        command_name = command.get("command_name")
        if not isinstance(command_name, str):
            self.feedback = "Command name is missing or is not a string object."
            print(f"Wrong command name: {command_name}")
        #Node name parsing
        node_name = command.get("node_name", '')
        if not isinstance(node_name, str):
            self.feedback = "Node name is missing or is not a string object."
            
        if node_name != '':
            split = node_name.split('-')
            if len(split) == 2 and split[1].isdigit():
                node_name = (split[0], int(split[1]))
            else:
                self.feedback = "Wrong node name format."
                print(f'Wrong node name format{node_name}')
        #Plan parsing
        plan = command.get("plan", [])
        if command_name == 'verify_plan':
            if not isinstance(plan, list):
                self.feedback = "PLan is missing or is not a list object."
                print(f"Wrong plan: {plan}")
        parced_plan = self._plan_parcer(plan)
            
        return command_name, node_name, parced_plan
    
    def _generator(self, message):
        self.conversation_history.append({"role": "user", "content": message})
        answer, tokens = self.llm.conversation_answer(conversation=self.conversation_history)
        self.conversation_history.append({"role": "assistant","content": answer})

        self.log['tokens'] += tokens
        if tokens > 8000:
            if len(self.conversation_history) > 4:
                del self.conversation_history[1:3]
        print("Tokens spend:", tokens )
        return answer

    def _simulate_plan(self, plan, graph):
        sim = SceneSimulator(graph)
        for action, node in plan:
            feedback = sim.action(action,node)
            if feedback:
                self.plan_in_robot_api = sim.plan_in_robot_api
                return False, feedback
        self.plan_in_robot_api = sim.plan_in_robot_api
        return True, ''


    def _plan_parcer(self, plan):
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

    def _path_planner(self, plan, relevant_graph):
        return plan
        pass
        new_plan = []
        # Assuming the robot's current node is stored in self.current_node
        current_node = self.simulator.graph.nodes[('agent',1)].get('location')

        for action, node in plan:
            match = re.match(r"([a-zA-Z_]+)(\d+)", node)
            if match:
                node = (match.group(1), int(match.group(2)))

            if action == 'goto':
                if node not in relevant_graph.nodes:
                    new_plan.append(('goto',node))
                    continue
                # Find the shortest path from current_node to the target node
                path = nx.shortest_path(
                    relevant_graph, source=current_node, target=node)
                # Add 'goto' actions for each intermediate node in the path (excluding the current node)
                for intermediate_node in path[1:]:
                    new_plan.append(('goto', intermediate_node))
                    current_node = intermediate_node  # Update the current node
            else:
                # For non-'goto' actions, simply add them to the new plan
                new_plan.append((action, node))

        return new_plan

    def _graph_to_str(self, graph):
        json_data = {
            "nodes": {
                "rooms": [],
                "agent": [],
                "asset": [],
                "objects": []
            },
            "links": []
        }
        # Collect nodes by type
        for node, attr in graph.nodes(data=True):
            node = node[0] +'-'+ str(node[1])
            node_type = attr.get('type')
            if node_type in ['object', 'asset']:
                affordances = attr['affordances'].copy()
                if 'put_inside' in affordances:
                    affordances.append('release')
                    affordances.remove('put_inside')
                if 'put_on' in affordances:
                    if 'release' not in affordances:
                        affordances.append('release')
                    affordances.remove('put_on')
                if 'pick_up' in affordances:
                    affordances.remove('pick_up')
                    affordances.append('pickup')

            if node_type == 'place':
                json_data["nodes"]["rooms"].append({"id": node})
            elif node_type == 'agent':
                json_data["nodes"]["agent"].append(
                    {
                        "location": attr['location'][0]+'-'+ str(attr['location'][1]),
                        "holding": attr['holding'],
                        "id": node, 
                    }
                    )
            elif node_type == 'asset':
                json_data["nodes"]["asset"].append({
                    "room": attr['place'][0] +'-'+str(attr['place'][1]),
                    "states": attr['states'],
                    "affordances": affordances,
                    "id": node,
                })
            elif node_type == 'object':
                json_data["nodes"]["objects"].append({
                    "affordances": affordances,
                    "state": f"{attr['relation']}({attr['related_to'][0] + '-'+ str(attr['related_to'][1])})",
                    "attributes": attr['states'] + attr['properties'],
                    "id": node,
                })
        # Collect edges
        for u, v in graph.edges():
            json_data["links"].append(f"{u[0]+'-'+ str(u[1])}<->{v[0] + '-'+  str(v[1])}")
        # Convert dictionary to JSON string and remove \t and \n characters
        json_str = json.dumps(json_data)
        #json_str = json.dumps(json_data).replace('{', '\n{').replace('\"objects\":','\n\"objects\":' ).replace('\"asset\":','\n\"asset\":' ).replace('\"links\":','\n\"links\":' ).replace('\"agent\":','\n\"agent\":' )
        return json_str
