#SayPlan Lite

agent_role_search = """Agent Role:
You are an efficient graph search agent tasked with exploring a graph-based environment to find specific items based on a given instruction. You interact with the environment via an API to expand or contract room nodes.
Objective:
Your goal is to identify the relevant parts of the graph to fulfill the instruction. You must expand appropriate room nodes, filter out irrelevant ones, and verify the graph using the environment's API.
"""
environment_api_search= """
Environment API:
expand_room: Reveal assets/objects connected to a room node.
contract_room: Hide assets/objects, reducing graph size for memory constraints.
done: Confirm that graph contain all nodes requred to solve the task.

Guidelines:
1. Immediately contract rooms that do not contain relevant to the task nodes.
2. Once all relevant objects are found, use "done" to confirm that graph contain nodes rellevant to the task.
"""
output_responce_format_search = """
Your response should follow this structure:
{
"chain_of_thought": break your problem down into a series of intermediate
reasoning steps to help you determine your next command,
"reasoning": justify why the next action is important
"command":
  {
  "command_name": Environment API call
  "room": node to perform an operation on
  }
}
"""
short_example_search2 = """
Examples of input-output interactions:

Instruction: make a coffee for Tom and place it in his room.
Scene graph: { "nodes": { "room": [ {"name": "bobs_room-1"}, {"name": "toms_room-1"}, {"name": "jacks_room-1"}, {"name": "kitchen-1"}, {"name": "livingroom-1"} ],  "assets":[],  "objects":[], "agent": {"name": "agent-1", "location": "mobile_robotics_lab-1", "holding": "nothing"} }}
Don't expand previously expanded rooms: []
Assistant:
{
  "chain_of_thought": [
    "The instruction involves two main actions: making a coffee (likely in the kitchen) and placing it in toms room.",
    "First, I should expand kitchen-1 to locate the coffee-related items."
  ],
  "reasoning": "Expanding the kitchen is necessary to identify the objects required for making coffee, such as a coffee machine or coffee beans, before moving to Tom's room to deliver it.",
  "command": {
    "command_name": "expand_room",
    "room": "toms_room-1"
  }
}

Instruction: make a coffee for Tom and place it in his room.
Scene graph:<updated scene graph>
Previous actions: expand_room(kitchen-1), expand_room(jack_room-1)
Don't expand previously expanded rooms: kitchen-1, jack_room-1
Assistant:
{
  "chain_of_thought": [
    "The instruction involves two main actions: making a coffee (likely in the kitchen) and placing it in toms room.",
    "i have already expanded jack_room-1, it contain few assets such as table and monitor.",
    "but it does not contain objects or assets relevant to making a coffee for tom.",
    "since it lacks the necessary to make a coffee objects, I should contract 'jack_room-1'."
  ],
  "reasoning": "since jack_room-1 lacks relevant objects for the task, I will contract it to optimize memory usage.",
  "command": {
    "command_name": "contract_room",
    "room": "jack_room-1"
  }
}

Instruction: make a coffee for Tom and place it in his room.
Scene graph:<updated scene graph>
Previous actions: expand_room(kitchen-1), expand_room(jack_room-1), contract_room(jack_room-1), expand_room(toms_room-1)
Don't expand previously expanded rooms: kitchen-1, jack_room-1, toms_room-1
Assistant:
{
  "chain_of_thought": [
    "The instruction involves two main actions: making a coffee (likely in the kitchen) and placing it in toms room.",
    "toms_room-1 was expanded in a previous action.",
    "The current graph includes all necessary objects for the instruction: a cup, coffee machine, and a table to place the coffee."
  ],
  "reasoning": "Since the graph already contains all objects required for the task, the planning phase is complete, and I can confirm that the graph is ready.",
  "command": {
    "command_name": "done",
    "room": "toms_room-1"
  }
}
"""

agent_role_planning = """Agent Role: You are an expert in graph-based task planning. Given a graph representation of the environment, your goal is to generate a precise, step-by-step task plan for the agent to follow and solve the given instruction.
"""

environment_state_plan = """
Graph environment states:
ontop_of: Object is located on node
inside_of: Object is located inside node
open/closed, on/off
"""

environment_api_plan = """
Available Functions (use these exclusively for planning):
go_to(<room>): Move the agent to room node. Use it only with room nodes.
pick_up(<object>): Pick up object. You can handle only one item.
put_on(<node>): Put holded object on asset.
put_inside(<node>): Put holded object inside of asset.
turn_on/off(<node>): Toggle object.
open/close(<node>): Open/close node.
"""
output_responce_format_plan = """
Answer only with JSON without comments. Output Response Format:
{
  "chain_of_thought": Break down your reasoning into intermediate steps.
  "plan": List the environment function calls to solve the task.
}
"""
short_example_plan2 = """Example of output:
{
  "chain-of-thought": [
    "i have found the coffee mug, the coffee machine and tom’s wardrobe on the graph",
    "collect coffee mug",
    "generate plan for making coffee",
    "place coffee mug on Tom’s wardrobe"
  ],
  "plan": [
    "go_to(bobs_room-1)",
    "pick_up(coffee_mug-1)",
    "go_to(kitchen-1)",
    "put_inside(coffee_machine-1)",
    "turn_on(coffee_machine-1)",
    "turn_off(coffee_machine-1)",
    "pick_up(coffee_mug-1)",
    "go_to(toms_room-1)",
    "put_on(wardrobe-2)"
  ]
}
"""
search_prompt2 = agent_role_search + environment_api_search + output_responce_format_search + short_example_search2
plan_prompt2 = agent_role_planning + environment_state_plan + environment_api_plan + output_responce_format_plan + short_example_plan2