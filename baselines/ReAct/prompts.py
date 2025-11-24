
agent_role_planning = """You are a robotic agent designed to assist with tasks in the environment. You can perform following actions on objects within the environment."""


environment_api_plan = """
Available actions (use these exclusively for planning):
think: Use this function to reason about the task and plan your actions.
go to object-id: Move to the room or object.
pick up object-id: Pick up object. You can handle only one item.
put on object-id: Put holded object on asset.
put inside object-id: Put holded object inside of asset.
turn on/off object-id: Toggle object.
open/close object-id: Open/close object.
done: Call it when task is complete.

Answer only with one action in format:
> <action> <argument>
"""

example = """
Here is example of task execution:
***
You are in environment with following places: kitchen-1, toms_room-1, jack_room-1.
You are in middle of kitchen-1
Your task is: make a coffee for Tom and place it in his room.
> think: To solve the task I need to find suitable container for coffee, then I need to find a coffee machine. Then bring it to Tom's room.
OK.
> go to kitchen-1
You are in middle of kitchen-1. Looking quickly around you you see counter-1, coffee_machine-1, table-1.
> go to table-1 
On the table-1 you see cup-1, plate-1, fork-1, banana-1
> think: Now i found cup now i need to take it and put in coffee machine.
OK.
> pick up cup-1
You pick up cup-1 from table-1.
> go to coffee_machine-1
You see turned off coffee_machine-1.
> put inside coffee_machine-1
You put cup-1 inside coffee_machine-1.
> turn on coffee_machine-1
You turn on coffee_machine-1.
> turn off coffee_machine-1
You turn off coffee_machine-1.
> pick up cup-1
You pick up cup-1 from coffee_machine-1.
> think: Now I need to take the cup to Tom's room.
> go to toms_room-1
You are in middle of toms_room-1. Looking quickly around you you see table-2, chair-1, shelf-1.
> put on table-2
You put cup-1 on table-2.
> think: I have made coffee for Tom and placed it on his desk so task is complete.
OK.
> done 
***
"""
init_prompt = agent_role_planning + environment_api_plan + example

VLM_prompt_describe = """
List all objects ontop or inside of *ASSET*. Specify the spatial relation (on top / inside) for each. If possible, use following names for objects: *OBJ_NAMES*"""

LLM_prompt_add_to_graph = """Given description of *ASSET* and list of possible objects in environment build subgraph of objects related only to "*ASSET*". Add and assign ID to all objects. Answer in structured JSON format without further explaination.
Possible object names: *OBJ_NAMES*

Description of environment: *DESCRIPTION*

Return the results in a predefined JSON format as follows:
[
  {
    "name": "object_name",
    "relation": "relation_type", 
    "related_to": "related_object_name",
    "states": "object_state"
  }
]

Example Output:
[
  {
    "name": "dishbowl-1",
    "relation": "ontop_of",
    "related_to": "bench-1",
    "states": ""
  },
  {
    "name": "apple-1",
    "relation": "inside_of",
    "related_to": "dishbowl-1",
    "states": ""
  },
  {
    "name": "apple-2",
    "relation": "inside_of",
    "related_to": "dishbowl-1",
    "states": ""
  },
  {
    "name": "bottle-1",
    "relation": null,
    "related_to": null,
    "states": "closed"
  }
]

Details:
1. States: Possible states are: open, closed, turned_on, turned_off.
2. Relations: Possible relations are: ontop_of, inside_of. Use these exclusivly to describe relation.
3. Null Values: If there is no state or relation, set the value as null or an empty string ("") as appropriate.
4. Dont assume anything.
5. Give every objects only one name from possible objects names.
"""