import networkx as nx
import copy

class SearchSimulator():
    def __init__(self, graph: nx.Graph):
        self.graph = graph.copy()
        self._reset_edges()
        self.visible_graph = copy.deepcopy(self.graph)

        self.expanded_rooms = []

    def _add_edges(self):
        G = self.graph
        for node_name in G.nodes:
            node = G.nodes[node_name]
            match node['type']:
                case 'place':
                    G.add_edge(node_name,('scene',1))
                case 'asset':
                    G.add_edge(node_name,node['place'])
                case 'object':
                    G.add_edge(node_name,node['related_to'])
                case 'agent':
                    G.add_edge(node_name,node['location'])
                case 'scene':
                    pass
                case _:
                    print(f"Unknown node type: {node['type']}")

    def _reset_edges(self):
        self.graph.remove_edges_from(list(self.graph.edges))
        self._add_edges()

    def collapse(self):
        self.visible_graph = copy.deepcopy(self.graph)
        nodes_to_remove = [node for node, attr in self.graph.nodes(
            data=True) if attr.get('type') not in ['scene', 'place', 'agent']]
        self.visible_graph.remove_nodes_from(nodes_to_remove)
        self.expanded_rooms = []
        return self.visible_graph

    def expand(self, node_name):
        if node_name not in self.graph:
            print(f'Node {node_name} not found in the graph')
            return self.visible_graph 
        node_type = self.graph.nodes[node_name].get('type')
        if node_type not in ['place','asset', 'object']:
            print(f'Node {node_name} is not a room')
            return self.visible_graph

        neighbors = list(self.graph.neighbors(node_name))
        for neighbor in neighbors:
            neighbor_type = self.graph.nodes[neighbor].get('type')
            match node_type:
                case 'place':
                    if neighbor_type not in  ['scene', 'agent']:
                        self.visible_graph.add_node(neighbor, **self.graph.nodes[neighbor])
                        self.expand(neighbor)
                case 'asset':
                    if neighbor != self.graph.nodes[node_name]['place']:
                        self.visible_graph.add_node(neighbor, **self.graph.nodes[neighbor])
                        self.expand(neighbor)
                case 'object':
                    if neighbor != self.graph.nodes[node_name]['related_to']:
                        self.visible_graph.add_node(neighbor, **self.graph.nodes[neighbor])
                        self.expand(neighbor)

        if self.graph.nodes[node_name].get('type') == 'place':
            self.expanded_rooms.append(node_name)
        return self.visible_graph

    def contract(self, node_name):
        if node_name not in self.graph:
            print(f'Node {node_name} not found in the graph')
            return self.visible_graph 
        node_type = self.graph.nodes[node_name].get('type')
        if node_type not in ['place', 'asset']:
            print(f'Node {node_name} is not a room or asset')
            return self.visible_graph
        if (node_type == 'place') and (node_name not in self.expanded_rooms):
            print(f'Node {node_name} not expanded')
            return self.visible_graph 

        neighbors = list(self.graph.neighbors(node_name))
        for neighbor in neighbors:
            neighbor_type = self.graph.nodes[neighbor].get('type')
            match node_type:
                case 'place':
                    if neighbor_type not in  ['scene', 'agent']:
                        self.contract(neighbor)
                        self.visible_graph.remove_node(neighbor)
                case 'asset':
                    if neighbor != self.graph.nodes[node_name]['place']:
                        self.contract(neighbor)
                        self.visible_graph.remove_node(neighbor)
                case 'object':
                    if neighbor != self.graph.nodes[node_name]['related_to']:
                        self.contract(neighbor)
                        self.visible_graph.remove_node(neighbor)

        if self.graph.nodes[node_name].get('type') == 'place':
            self.expanded_rooms.remove(node_name)
        return self.visible_graph
