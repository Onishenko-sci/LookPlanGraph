import networkx as nx
import copy


MAX_OBJECTS_DEEP = 10

class SceneSimulator():
    def __init__(self, graph: nx.Graph):
        self.graph = copy.deepcopy(graph)
        self._reset_edges(self.graph)

    def _add_edges(self, graph):
        try:
            for node_name in graph.nodes:
                node = graph.nodes[node_name]
                match node['type']:
                    case 'place':
                        graph.add_edge(node_name,('scene',1))
                    case 'asset':
                        graph.add_edge(node_name,node['place'])
                    case 'object':
                        graph.add_edge(node_name,node['related_to'])
                    case 'agent':
                        graph.add_edge(node_name,node['location'])
                    case 'scene':
                        pass
                    case _:
                        print(f"Unknown node type: {node['type']}")
        except:
            print("Dictionary changed size during iteration")

    def _reset_edges(self, graph):
        self.graph.remove_edges_from(list(graph.edges))
        self._add_edges(graph)

    def is_accessible(self, node):
        if node['type'] != 'object':
            return True, ''
        for _ in range(MAX_OBJECTS_DEEP):
            parent_name = node['related_to']
            parent = self.graph.nodes[parent_name]
            if parent['type'] == 'agent':
                return True, ''
            if 'closed' in parent['states'] and node['relation'] == 'inside_of':
                return False, parent_name
            if parent['type'] != 'object':
                return True, ''
            node = parent
        return True, ''
    
    def find_place(self, node):
        for _ in range(MAX_OBJECTS_DEEP+1):
            if node['type'] == 'asset':
                return node['place']
            if node['type'] == 'agent':
                return node['location']
            parent_name = node['related_to']
            node = self.graph.nodes[parent_name]

    def action(self, action, node_name):
        G = self.graph
        if action == 'done':
            return 0
        if node_name not in G:
            return 1, f"Not found object {node_name}."
        
        node = G.nodes[node_name]
        agent = G.nodes[('agent',1)]
        sayplan_name = f"{node_name[0]}-{node_name[1]}"

        if action in ['put_on', 'put_inside', 'pick_up', 'open', 'close', 'turn_on', 'turn_off'] and node['type'] not in ['asset', 'object']:
            return 1, f"Action {action}({sayplan_name}) is wrong. You can interact only with asset and objects."
        
        accesible, parent_name = self.is_accessible(node)

        if not accesible:
            return 1, f"Action {action}({sayplan_name}) is wrong.{sayplan_name} in not accesible because {parent_name} is closed."
        
        if action == 'go_to' and node['type'] not in ['place', 'asset']:
            return 1, f"Action {action}({sayplan_name}) is wrong. {sayplan_name} is not a room or furniture to go."

        if node['type'] in ['asset', 'object'] and action in ['put_on', 'put_inside', 'pick_up', 'open', 'close', 'turn_on', 'turn_off'] and action not in node['affordances']:
            return 1, f"Action {action}({sayplan_name}) is wrong. It is not possible to {action} {sayplan_name}"
        
        if action not in ['go_to', 'done'] and agent['location'] != self.find_place(node):
            return 1, f"Action {action}({sayplan_name}) is wrong. Agent not in the same room with {node_name}."

        match action:
            case 'go_to':
                if node['type'] == 'asset':
                    if node['place'] != agent['location']:
                        return 1, f"Action {action}({sayplan_name}) is wrong. There is no {sayplan_name} in this room."
                    feedback = f'You see {sayplan_name} in states {node["states"]}.'
                    on = []
                    inside = []
                    for neighbor in self.graph.neighbors(node_name):
                        attr = self.graph.nodes[neighbor]
                        if attr['type'] == 'object':
                            if attr['relation'] == 'ontop_of':
                                on.append(f"{neighbor[0]}-{neighbor[1]}")
                            else:
                                inside.append(f"{neighbor[0]}-{neighbor[1]}")

                            for deep_neighbor in self.graph.neighbors(neighbor):
                                deep_attr = self.graph.nodes[deep_neighbor]
                                if deep_attr['type'] == 'object':
                                    if attr['relation'] == 'ontop_of':
                                        on.append(f"{deep_neighbor[0]}-{deep_neighbor[1]}")
                                    else:
                                        inside.append(f"{deep_neighbor[0]}-{deep_neighbor[1]}")

                    if len(on) != 0:
                        feedback += f' On the {sayplan_name} you see {", ".join(on)}.'
                    if len(inside) != 0 and 'closed' not in node['states']:
                        feedback += f' Inside you see {", ".join(inside)}.'
                    if len(on) == 0 and len(inside) == 0:
                        feedback += f" {sayplan_name} is empty."
                    return 2, feedback
                else:
                    agent['location'] = node_name
                    return 0, 'Environment description.'

            case 'pick_up':
                if agent['holding'] != '':
                    return 1, f"Action {action}({sayplan_name}) is wrong. You can hold only one object. You are already holding {agent['holding']}"
                if (node['type'] != 'object'):
                    return 1, f"Action {action}({sayplan_name}) is wrong. You can pick_up only object nodes."

                loc = node['related_to']
                agent['holding'] = node_name
                node['relation'] = 'inside_hand'
                node['related_to'] = ('agent',1)
                return 0, f"You picked up {sayplan_name} from {loc[0]}-{loc[1]}."
            
            case 'put_on':
                if agent['holding'] == '':
                    return 1, f"Action {action}({sayplan_name}) is wrong. You don't holding something to put"

                obj = agent['holding']
                G.nodes[agent['holding']]['relation'] = 'ontop_of'
                G.nodes[agent['holding']]['related_to'] = node_name
                agent['holding'] = ''
                return 0, f"You put {obj[0]}-{obj[1]} on {sayplan_name}."

            case 'put_inside':
                if agent['holding'] == '':
                    return 1, f"Action {action}({sayplan_name}) is wrong. You don't holding something to put"
                if agent['holding'] == node_name:
                    return 1, f"Action {action}({sayplan_name}) is wrong. An object cannot be placed inside itself."
                if 'closed' in node['states']:
                    return 1, f"Action {action}({sayplan_name}) is wrong. You cant put objects inside of closed {sayplan_name}"

                obj = agent['holding']
                G.nodes[agent['holding']]['relation'] = 'inside_of'
                G.nodes[agent['holding']]['related_to'] = node_name
                agent['holding'] = ''
                return 0, f"You put {obj[0]}-{obj[1]} inside {sayplan_name}."

            case 'open':
                if 'open' in node['states']:
                    return 1, f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already open"

                node['states'].remove('closed')
                node['states'].append('open')
                return 0, f"You opened {sayplan_name}."  
            case 'close':
                if 'closed' in node['states']:
                    return 1, f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already closed"

                node['states'].remove('open')
                node['states'].append('closed')
                return 0, f"You closed {sayplan_name}."

            case 'turn_on':
                if 'on' in node['states']:
                    return 1, f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already turned on"
                if 'off' in node['states']:
                    node['states'].remove('off')
                node['states'].append('on')
                return 0, f"You turned on {sayplan_name}."

            case 'turn_off':
                if 'off' in node['states']:
                    return 1, f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already off"
                if 'on' in node['states']:
                    node['states'].remove('on')
                node['states'].append('off')
                return 0, f"You turned off {sayplan_name}."

            case 'done':
                return 0, 'Done'
            case _:
              return 1, f"Action {action} is wrong. No such action as {action}."

        return 0, "Nothing to say."