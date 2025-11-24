import networkx as nx
import copy

class GraphParser:
    def __init__(self, graph, scene_name):
        self.graph = copy.deepcopy(graph)
        self.scene_name = scene_name
        self.nodes_counter = {}
        self.G = nx.Graph()
        self.lost_nodes_ids = []
        self.ids_translator = {}


    def find_my_place(self, node_id):
        for edge in self.graph['edges']:
            if edge['from_id'] == node_id and edge['relation_type'] == 'INSIDE':
                to_id = edge['to_id']
                for node in self.G.nodes():
                    if node[1] == to_id and self.G.nodes[node]['type'] == 'place':
                        return node
        print(f'Room not found for asset with ID {node_id}')
        return ('scene', 0)

    def find_my_asset(self,node_id):
      for edge in self.graph['edges']:
          if edge['from_id'] == node_id and edge['relation_type'] in ['INSIDE', 'ON']:
              to_id = edge['to_id']
              for node in self.G.nodes():
                  if node[1] == to_id and self.G.nodes[node]['type'] == 'asset':
                      if edge['relation_type'] == 'INSIDE':
                        return 'inside_of', node
                      else:
                        return 'ontop_of', node
                    
      self.lost_nodes_ids.append(node_id)
      return 'ontop_of', ('scene', 0)

    def find_my_object(self,node_id, object_tray=10):
      lost_connections = []
      for edge in self.graph['edges']:
          if edge['from_id'] == node_id and edge['relation_type'] in ['INSIDE', 'ON']:
              to_id = edge['to_id']

              for node in self.G.nodes():
                  if node[1] == to_id and self.G.nodes[node]['type'] == 'object':
                      if edge['relation_type'] == 'INSIDE':
                        return 'inside_of', node
                      else:
                        return 'ontop_of', node

              if to_id in self.lost_nodes_ids:
                lost_connections.append((node_id, to_id))

      for i in range(object_tray):
        if lost_connections == []:
          break
        for node_id, to_id in lost_connections:
            for node in self.G.nodes():
                if node[1] == to_id and self.G.nodes[node]['type'] == 'object':
                    if edge['relation_type'] == 'INSIDE':
                      lost_connections.remove((node_id, to_id))
                      return 'inside_of', node
                    else:
                      lost_connections.remove((node_id, to_id))
                      return 'ontop_of', node
      return 'ontop_of', ('scene', 0)

    def check_states(self, node):
      states = []
      if "OPEN" in node['states']:
        states.append('open')
      if "CLOSED" in node['states']:
        states.append('closed')
      if "ON" in node['states']:
        states.append('on')
      if "OFF" in node['states']:
        states.append('off')
      return states

    def check_affordances(self, node):
      afford = []
      if "GRABBABLE" in node['properties']:
        afford.append('pick_up')
      if "SURFACES" in node['properties']:
        afford.append('put_on')
      if "CONTAINERS" in node['properties']:
        afford.append('put_inside')
      if "HAS_SWITCH" in node['properties']:
        afford.append('turn_on')
        afford.append('turn_off')
      if "CAN_OPEN" in node['properties']:
        afford.append('open')
        afford.append('close')

      return afford

    def add_assets(self):
        for node in self.graph['nodes']:
            name = node['class_name']
            if "GRABBABLE" not in node['properties'] and node['category'] not in ['Rooms', 'Floors', 'Floor', 'Doors', 'Walls', "Ceiling", "Characters" ]:
              self.G.add_node(
                  (name, node['id']),
                  place= self.find_my_place(node['id']),
                  states=self.check_states(node),
                  affordances=self.check_affordances(node),
                  properties=[],
                  type='asset'
              )

    def add_agents(self):
        for node in self.graph['nodes']:
            name = node['class_name']
            if node['category'] == "Characters":
              #print("Adding charaster")
              self.G.add_node(
                  ('agent', node['id']),
                  location= self.find_my_place(node['id']),
                  holding='',
                  type='agent'
              )

    def add_objects(self):
        for node in self.graph['nodes']:
            name = node['class_name']
            if "GRABBABLE" in node['properties']:
              relation, related_to = self.find_my_asset(node['id'])
              if related_to != ('scene', 0):
                self.G.add_node(
                    (name, node['id']),
                    relation=relation,
                    related_to=related_to,
                    states=self.check_states(node),
                    affordances=self.check_affordances(node),
                    properties=[],
                    type='object'
                )

    def add_lost_nodes(self): #Asset not added or located on object
        for node in self.graph['nodes']:
          name = node['class_name']
          if node['id'] in self.lost_nodes_ids:
              relation, related_to = self.find_my_object(node['id'])

              if related_to == ('scene',0):
                node_place = self.find_my_place(node['id'])
                self.G.add_node(
                    (name, node['id']),
                    place= node_place,
                    states=self.check_states(node),
                    affordances=self.check_affordances(node),
                    properties=[],
                    type='asset'
                )
                #print(f"Add lost node ('{name}', {node['id']}) and add it as asset into {node_place}")
              else:
                self.G.add_node(
                    (name, node['id']),
                    relation=relation,
                    related_to=related_to,
                    states=self.check_states(node),
                    affordances=self.check_affordances(node),
                    properties=[],
                    type='object'
                )
                #print(f"Add lost node ('{name}', {node['id']}) and add as object it into {related_to}")
              self.lost_nodes_ids.remove(node['id'])
    
    def change_ids(self):
        names_counter = {}
        relabel = {}
        for node in self.G.nodes():
            key = node[0]  
            if key in names_counter:
                names_counter[key] += 1
                relabel[(key,node[1])] = (key, names_counter[key] )
            else:
                names_counter[key] = 1
                relabel[(key,node[1])] = (key,1)
        
        nx.relabel_nodes(self.G, relabel, copy=False)

        for node, attr in self.G.nodes(data=True):
           match attr['type']:
              case 'agent':
                 attr['location'] = relabel[attr['location']]
              case 'object':
                 attr['related_to'] = relabel[attr['related_to']]
              case 'asset':
                 attr['place'] = relabel[attr['place']]
              case _:
                 pass
        #return  ('wallet', 2) to ('wallet', 1120) dict
        self.vh_sp_ids = relabel
        self.sp_vh_ids = {v: k for k, v in reversed(relabel.items())}
        return self.sp_vh_ids
       

    def parse_graph(self):
        graph = self.graph
        G = self.G

        nodes = graph['nodes']
        edges = graph['edges']

        # Initialize Scene
        G.add_node(('scene', 0), name=self.scene_name, type='scene')
        # Add rooms
        for node in nodes:
            name = node['class_name']
            # Add room nodes to the graph
            if node['category'] == 'Rooms':
                G.add_node((name, node['id']), type='place')
        #Add nodes
        self.add_assets()
        self.add_agents()
        self.add_objects()
        self.add_lost_nodes()

        #print("Missing nodes:")
        for node in nodes:
          if node['category'] in [ 'Rooms', 'Floors', 'Floor', 'Doors', 'Walls', "Ceiling" ]:
            continue
          found = False
          for nod in G.nodes():
            if nod[1] == node['id']:
              found = True
              break
          if not found:
            print(f"Node {node['id']} not found. Category =  {node['category']}  Class = {node['class_name']} ")

        self.ids_translator = self.change_ids()
        return G