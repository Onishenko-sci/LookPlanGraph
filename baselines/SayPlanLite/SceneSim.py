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
        if node_name not in G:
            return f"Node {node_name} not found in the graph. Try look on or inside assets."
        if action == 'done':
            return 0
        
        
        node = G.nodes[node_name]
        agent = G.nodes[('agent',1)]
        sayplan_name = f"{node_name[0]}-{node_name[1]}"

        if action in ['put_on', 'put_inside', 'pick_up', 'open', 'close', 'turn_on', 'turn_off'] and node['type'] not in ['asset', 'object']:
            return f"Action {action}({sayplan_name}) is wrong. You can interact only with asset and object node."
        
        accesible, parent_name = self.is_accessible(node)
        if not accesible:
            return f"Action {action}({sayplan_name}) is wrong.{sayplan_name} in not accesible because {parent_name} is closed."
        
        if action == 'go_to' and node['type'] != 'place':
            return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} is not a room to go."

        if node['type'] in ['asset', 'object'] and action not in node['affordances']:
            return f"Action {action}({sayplan_name}) is wrong. It is not possible to {action} {sayplan_name}"
        
        if action not in ['go_to', 'done'] and agent['location'] != self.find_place(node):
            return f"Action {action}({sayplan_name}) is wrong. Agent not in the same room with {node_name}."

        match action:
            case 'go_to':
                agent['location'] = node_name

            case 'pick_up':
                if agent['holding'] != '':
                    return f"Action {action}({sayplan_name}) is wrong. Agent can hold only one object. Agent aldeady holding {agent['holding']}"
                if (node['type'] != 'object'):
                    return f"Action {action}({sayplan_name}) is wrong. Agent can pick_up only object nodes."

                agent['holding'] = node_name
                node['relation'] = 'inside_hand'
                node['related_to'] = ('agent',1)
            case 'put_on':
                if agent['holding'] == '':
                    return f"Action {action}({sayplan_name}) is wrong. Agent don't holding something to put"

                G.nodes[agent['holding']]['relation'] = 'ontop_of'
                G.nodes[agent['holding']]['related_to'] = node_name
                agent['holding'] = ''

            case 'put_inside':
                if agent['holding'] == '':
                    return f"Action {action}({sayplan_name}) is wrong. Agent don't holding something to put"
                if agent['holding'] == node:
                    return f"Action {action}({sayplan_name}) is wrong. An object cannot be placed inside itself."
                if 'closed' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant put objects inside of closed {sayplan_name}"

                G.nodes[agent['holding']]['relation'] = 'inside_of'
                G.nodes[agent['holding']]['related_to'] = node_name
                agent['holding'] = ''
            case 'open':
                if 'open' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already open"

                node['states'].remove('closed')
                node['states'].append('open')
            case 'close':
                if 'closed' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already closed"

                node['states'].remove('open')
                node['states'].append('closed')
            case 'turn_on':
                if 'on' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already turned on"
                if 'off' in node['states']:
                    node['states'].remove('off')
                node['states'].append('on')

            case 'turn_off':
                if 'off' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already off"
                if 'on' in node['states']:
                    node['states'].remove('on')
                node['states'].append('off')
                
            case 'done':
                pass
            case _:
              return f"Action {action} is wrong. No such action as {action}."

        self._reset_edges(self.graph)
        return 0