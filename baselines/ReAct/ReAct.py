import networkx as nx
import json
import copy
from .prompts import *
from .SceneSim import SceneSimulator
from .Augment import GraphAugmentation
from collections import defaultdict

MAX_REPLAN_ATTEMPTS = 3

class ReAct:
    def __init__(self, starting_graph: nx.Graph, llm, vlm):
        self.task = ''
        self.dialogue = []
        self.graph = copy.deepcopy(starting_graph)
        self.counter = 0
        self.llm = llm
        self.vlm = vlm
        self.log = {
            'tokens': 0,
            'augmentation_tokens': 0,
            'dialogue': [],
            'vlm_log': []
        }
        self.goal_reached = False
        self.discovered_objects = []
        #Remove all objects
        nodes_to_remove = []
        for node in self.graph.nodes:
            if self.graph.nodes[node]['type'] == 'object':
                nodes_to_remove.append(node)

        self.augmentator = GraphAugmentation(self.graph,vlm)
        self.graph.remove_nodes_from(nodes_to_remove)
        self._reset_edges()

    def set_task(self, task):
        self.task = task
        self.dialogue = []
        self.goal_reached = False
        pass

    def get_action(self):
        """
        Get action from ReAct agent.
        """
        if len(self.dialogue) == 0:
            self.dialogue.append({'role':'user', 'content': init_prompt})
            prompt = self._scene_description(describe_env=True)
            prompt+= f"Your task is: {self.task}\n"
            self.dialogue.append({'role':'user', 'content': prompt})
            print("---USER_INIT----")
            print(init_prompt)
            print("---USER----")
            print(prompt)

        attempts = 0
        num_inner_actions = 0
        # Inner actions are think, go_to when used on discovered asset and actions with error. They does not require action execution in scene.
        # Go_to require action execution only if asset was not previously investigated.
        while attempts < MAX_REPLAN_ATTEMPTS:
            answer = self._prompt_lm()
            self.dialogue.append({'role':'assistant', 'content': answer})
            print("---ASSISTANT----")
            print(answer)
            action, argument = self._parse_answer(answer)
            error_code, feedback = self._get_feedback(action, argument)

            if error_code == 1: #Error
                attempts += 1
                self.dialogue.append({'role':'user', 'content': feedback})
                print("---USER----")
                print(feedback)
            elif error_code in [2, 3]: #Inner action 2 - go_to; 3 - think
                if num_inner_actions > 2:
                    attempts += 1
                num_inner_actions += 1
                if error_code == 2:
                    if argument not in self.discovered_objects:
                        num_inner_actions -= 1
                        self.discovered_objects.append(argument)
                        return ('discover_objects', argument)
                        
                    self.dialogue.append({'role':'user', 'content': feedback}) 
                    print("---USER----")
                    print(feedback)
                    
                if error_code == 3:
                    self.dialogue.append({'role':'user', 'content': feedback})
                    print("---USER----")
                    print(feedback)
            else:
                self.dialogue.append({'role':'user', 'content': feedback})
                print("---USER----")
                print(feedback)
                break

        if attempts == MAX_REPLAN_ATTEMPTS:
            self.goal_reached = True

        return action, argument

    def _get_feedback(self, action, argument):
        """
        Get user feedback from scene simulator.
        Error codes:\n
        0 - Action is feasble, feedback from scene is provided.\n
        1 - Action is not feasible, feedback with error description provided.\n
        2 - Exploration action 'go_to' involved. Description of asset is provided.\n
        3 - "Think" action is provided. Feedback on reasoning always "OK" 
        """
        if action == '':
            feedback = 'Can not parse action from answer. Answer only with one action at the time.'
            return 1, feedback
        if action == 'think':
            feedback = 'OK.'
            return 3, feedback
        if action == 'done':
            self.goal_reached = True
            return 0, 'Done called'

        sim = SceneSimulator(self.graph)
        error_flag, feedback = sim.action(action, argument)
        sim._reset_edges(sim.graph)
        self.graph = sim.graph
        if feedback == 'Environment description.':
            feedback = self._scene_description(describe_env=False)

        return error_flag, feedback

    def _prompt_lm(self):
        answer, tokens = self.llm.conversation_answer(conversation=self.dialogue)
        self.log['tokens'] += tokens
        return answer

    def _parse_answer(self, answer):
        """
        Gets string answer from llm and return action and argument formated to Simulation format ('go_to', ('object_name', object_id)) 
        Possible actions:
            think: <thought>
            go to object-id: Move to the room or object.
            pick up object-id: Pick up object. You can handle only one item.
            put on object-id: Put holded object on asset.
            put inside object-id: Put holded object inside of asset.
            turn on/off object-id: Toggle object.
            open/close object-id: Open/close object.
            done: Call it when task is complete.
        """
        action = ''
        argument = '' 
        lines = answer.split('\n')
        correct_line = ''
        for line in lines:
            if len(line) > 0 and line[0] == '>':
                correct_line = line
        words = correct_line.lstrip('> ').split(' ')

        try:
            if words[0] in ['go', 'pick', 'put', 'turn'] and len(words) > 2:
                if words[0] == 'go':
                    action = 'go_to'
                elif words[0] == 'pick':
                    action = 'pick_up'
                elif words[0] == 'put' and words[1]  in ['inside', 'on']:
                    action = 'put_' + words[1]
                elif words[0] == 'turn' and words[1] in ['on', 'off']:
                    action = 'turn_' + words[1]
                node = words[2].split('-')
                argument = (node[0], int(node[1]))
            elif words[0] in ['think:', 'open', 'close'] and len(words) > 1:
                if words[0] == 'think:':
                    action = 'think'
                    argument = ' '.join(words[1:])
                elif words[0] in ['open', 'close']:
                    action = words[0]
                    node = words[1].split('-')
                    argument = (node[0], int(node[1]))
                elif words[0] == 'done':
                    action = 'done'
                    argument = ''
            elif words[0] == 'done':
                action = 'done'
            else:
                print(f"DEBUG: Could not parse action from answer:\"{answer}\"")
                return '', ''
        except Exception as e:
            print("DEBUG: Error occurred while parsing answer:", e)
            return '', ''
        return action, argument

    def _scene_description(self, describe_env = False):
        description = ''
        places = []
        assets = []
        location  = self.graph.nodes[('agent',1)]['location']

        for node, attr in self.graph.nodes(data=True):
            if attr.get("type") == "place":
                places.append(f"{node[0]}-{node[1]}")
            elif attr.get("type") == "asset":
                if attr['place'] == location:
                    assets.append(f"{node[0]}-{node[1]}")

        if describe_env:
            description += f"You are in environment with following places: {', '.join(places)}\n"
        description += f"You are in the middle of {location[0]}-{location[1]}.\n"
        description += f"Looking quickly around you you see {', '.join(assets)}\n"

        return description

    def _reset_edges(self):
        graph = self.graph
        graph.remove_edges_from(list(graph.edges))
        for node_name in graph.nodes:
            node = graph.nodes[node_name]
            try:
                match node["type"]:
                    case "place":
                        graph.add_edge(node_name, ("scene", 1))
                    case "asset":
                        graph.add_edge(node_name, node["place"])
                    case "object":
                        graph.add_edge(node_name, node["related_to"])
                    case "unseen_object":
                        graph.add_edge(node_name, node["related_to"])
                    case "agent":
                        graph.add_edge(node_name, node["location"])
                    case "scene":
                        pass
                    case _:
                        print(f"Unknown node type: {node['type']}")
            except Exception as e:
                raise ValueError(f"Error during reseting edges. When edge from {node_name} added. Attributes are: {node}")
        return
    
# Graph augmentation
    def augment_graph(self, image):
        print(f"Provide image for {self.discovered_objects[-1]}")
        self.graph, added_objects = self.augmentator.describe_process_image(self.discovered_objects[-1], image, add_prior=False)
        print(f"Added objects: {added_objects}")
        
        # Create description of asset  and provide it to agent.
        error_code, feedback = self._get_feedback('go_to', self.discovered_objects[-1])
        self.dialogue.append({'role':'user', 'content': feedback})
        print("---USER AUGMENTATION FROM IMAGE----")
        print(feedback)

        return added_objects