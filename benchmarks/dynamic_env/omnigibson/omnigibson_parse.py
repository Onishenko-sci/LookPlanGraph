import pickle 
import json
import copy
import networkx as nx

with open("./behaviour52_dynamic.json", 'r') as f:
    tasks = json.load(f)

with open("../../grasif/behaviour1k/behaviour177.pkl", 'rb') as f:
    graphs = pickle.load(f)

new_data = []
for task in tasks:
    fake = task['fake_place']
    obj = (task['object'].split('-')[0], int(task['object'].split('-')[1]))
    remove = []
    if 'remove_objects' in task:
        objects = task['remove_objects'].split(',')
        for rem_obj in objects:
            node_name, id = rem_obj.split('-')
            remove.append((node_name, int(id)))

    for g in graphs:
        if g['name'] == task['name']:
            mapping = {}
            for node in g['init'].nodes():
                new_name = node[0].replace("__", "_")
                new_node = (new_name, node[1])
                mapping[node] = new_node

            for node, attr in g['init'].nodes(data=True):
                if attr['type'] in ['object', 'unseen_object'] and attr['related_to'] in mapping.keys():
                    print(node)
                    attr['related_to'] = mapping[attr['related_to']]

            for node, attr in g['goal'].nodes(data=True):
                if attr['type'] in ['object', 'unseen_object'] and attr['related_to'] in mapping.keys():
                    attr['related_to'] = mapping[attr['related_to']]

            print(task['name'])
            print(mapping.keys())

            init = nx.relabel_nodes(g['init'], mapping, copy=False)
            goal = nx.relabel_nodes(g['goal'], mapping, copy=False)
    print(remove)    
    init.remove_nodes_from(remove)
    goal.remove_nodes_from(remove)

    fake_init = copy.deepcopy(init)

    words = fake.split(' ')
    if len(words) == 1:
        fake_position = (words[0].split('-')[0],  int(words[0].split('-')[1]))
        fake_init.nodes[obj]['related_to'] = fake_position
        fake_init.nodes[obj]['relation'] = 'ontop_of'
    else:
        fake_position = (words[0].split('-')[0],  int(words[0].split('-')[1]))
        asset_room = (words[2].split('-')[0],  int(words[2].split('-')[1]))
        fake_init.add_node(fake_position, type='asset', place=asset_room, states=[],affordances=['put_on'], properties=[])
        fake_init.nodes[obj]['related_to'] = fake_position
        fake_init.nodes[obj]['relation'] = 'ontop_of'

    new_dict = {}
    for key in task['images']:
        i = key.rfind('_')
        if i != -1:
            asset = (key[:i], int(key[i+1:]))
        new_dict[asset] = task['images'][key]

    entity = {
        'id': task['id'],
        'name': task['name'],
        'task': task['task'],
        'object': obj,
        'fake_place': fake_position,
        'fake_init': fake_init,
        'init': init,
        'goal': goal,
        'images': new_dict,
    }

    new_data.append(entity)

print(len(new_data))

with open("./behaviour52_dynamic.pkl", 'wb') as f:
    pickle.dump(new_data, f)