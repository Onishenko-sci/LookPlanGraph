import networkx as nx
import copy
MAX_OBJECTS_DEEP = 10

class SceneSimulator():
    def __init__(self, graph: nx.Graph):
        self.G = copy.deepcopy(graph)
        self.reset_edges()
        self.accessed_node = ''
        self.plan_in_robot_api = []

    def add_edges(self):
        G = self.G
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

    def reset_edges(self):
        self.G.remove_edges_from(list(self.G.edges))
        self.add_edges()

    def find_my_asset(self, node):
        if node['type'] != 'object':
            return node
        child = node
        parent_name = child['related_to']
        parent = self.G.nodes[parent_name]
        for _ in range(MAX_OBJECTS_DEEP):
            if parent['type'] != 'object':
                print(parent_name)
                break
            child = parent
            parent_name = child['related_to']
            parent = self.G.nodes[parent_name]
        return parent_name
    
    def is_accessible(self, node):
        accesible = True
        child = node
        if node['type'] != 'object':
            return accesible
        parent_name = child['related_to']
        parent = self.G.nodes[parent_name]
        for _ in range(MAX_OBJECTS_DEEP):
            if parent['type'] == 'agent':
                return True
            if 'closed' in parent['states'] and child['relation'] == 'inside_of':
                accesible = False
                return accesible
            if parent['type'] != 'object':
                return accesible
            child = parent
            parent_name = child['related_to']
            parent = self.G.nodes[parent_name]
        #return accesible
    
    def action(self, action, node_name):  
        G = self.G
        if node_name not in G.nodes():
            return f"Action {action}{node_name} wrong. Node {node_name} not found in the graph."

        node = G.nodes[node_name]
        agent = G.nodes[('agent',1)]
        sayplan_name = node_name[0] +'-'+str(node_name[1])
        match action:
            case 'goto':
                if node['type'] != 'place':
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} is not a room to go."
                agent['location'] = node_name
                self.accessed_node = ''
                self.plan_in_robot_api.append(('go_to', node_name))

            case 'access':
                if node['type'] not in ['asset', 'object']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} is not a asset or object to access."
                
                if node['type'] == 'asset' and node['place'] != agent['location']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} not in the same room as agent."

                if agent['holding'] == node_name:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant access object in his hand. Put object somwhere first."
                if node['type'] == 'object' and G.nodes[self.find_my_asset(node)]['place'] != agent['location']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} not in the same room as agent."
                if not self.is_accessible(node):
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} is not accessible. Open related node."
                self.accessed_node = node_name

            case 'pickup':
                if node['type'] != 'object':
                    return f"Action {action}({sayplan_name}) is wrong. Agent can pick_up only objects nodes."
                if node['related_to'] != self.accessed_node:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant pick up object without access to parent node {node['related_to']}."
                if 'pick_up' not in node['affordances']:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant pick up {sayplan_name}"
                if agent['holding'] != '':
                    return f"Action {action}({sayplan_name}) is wrong. Agent can hold only one object. Agent aldeady holding {agent['holding']}"
                if not self.is_accessible(node):
                    return f"Action {action}({sayplan_name}) is wrong.{sayplan_name} in inside of closed {node['related_to']}"
                agent['holding'] = node_name
                node['relation'] = 'inside_hand'
                node['related_to'] = ('agent',1)
                self.plan_in_robot_api.append(('pick_up', node_name))

            case 'release':
                if self.accessed_node == '':
                    return f"Action {action}({sayplan_name}) is wrong. Agent don't have access to any node"
                if agent['holding'] == '':
                    return f"Action {action}({sayplan_name}) is wrong. Agent don't holding something to put"
                attr = self.G.nodes[self.accessed_node]
                if 'put_inside' in attr['affordances'] and 'open' in attr['states']:
                    G.nodes[agent['holding']]['relation'] = 'inside_of'
                    G.nodes[agent['holding']]['related_to'] = self.accessed_node
                    self.plan_in_robot_api.append(('put_inside', self.accessed_node))
                    agent['holding'] = ''
                elif 'put_on' in attr['affordances']:
                    G.nodes[agent['holding']]['relation'] = 'ontop_of'
                    G.nodes[agent['holding']]['related_to'] = self.accessed_node
                    self.plan_in_robot_api.append(('put_on', self.accessed_node))
                    agent['holding'] = ''
                elif 'put_inside' in attr['affordances']:
                    return f"Action {action}({sayplan_name}) is wrong. Open accessed node before releasing inside"
                else:
                    return f"Action {action}({sayplan_name}) is wrong. You can't release objects on accessed node"

            case 'open':
                if 'open' not in node['affordances']:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant open {sayplan_name}"
                if node_name != self.accessed_node:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant open not accessed node."
                if 'open' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already open"
                node['states'].remove('closed')
                node['states'].append('open')
                self.plan_in_robot_api.append(('open', node_name))

            case 'close':
                if 'close' not in node['affordances']:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant close {sayplan_name}"
                if node_name != self.accessed_node:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant close not accessed node."
                if 'closed' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already closed"
                self.plan_in_robot_api.append(('close', node_name))
                node['states'].remove('open')
                node['states'].append('closed')

            case 'turn_on':
                if node_name != self.accessed_node:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant turn on not accessed node."
                if 'turn_on' not in node['affordances']:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant turn_on {sayplan_name}"
                if 'on' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already turned on"
                node['states'].remove('off')
                node['states'].append('on')
                self.plan_in_robot_api.append(('turn_on', node_name))

            case 'turn_off':
                if node_name != self.accessed_node:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant turn off not accessed node."
                if 'turn_off' not in node['affordances']:
                    return f"Action {action}({sayplan_name}) is wrong. Agent cant turn_off {sayplan_name}"
                if 'off' in node['states']:
                    return f"Action {action}({sayplan_name}) is wrong. {sayplan_name} already off"
                
                node['states'].remove('on')
                node['states'].append('off')
                self.plan_in_robot_api.append(('turn_off', node_name))
            case _:
              return f"Action {action}({sayplan_name}) is wrong. No such action as {action}. Use actions from Environment Functions"

        self.reset_edges()
        return 0