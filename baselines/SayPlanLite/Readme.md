# SayPlan Lite

SayPlanLite is a lightweight version of SayPlan. It features:
- A shorter graph representation to optimize performance.
- Divided API prompts that improve the method's behavior on smaller LLMs.

## Requirements

To utilize SayPlan Lite, ensure the following libraries and tools are installed:

- **Python Libraries**:
  - `networkx`: For graph-based operations.
  - `ollama`: For interfacing with Ollama models.
  - `openai`: For using OpenAI's suite of models.
  
### Ollama

**Ollama Server**: A running instance of the [Ollama server](https://ollama.com/) is required on your computer to interact with Ollama models.

### OpenAI API

To use OpenAI's API services:

1. Obtain an API key from OpenAI.
2. Set the `OPENAI_API_KEY` environment variable on your system for authentication:

   ```bash
   export OPENAI_API_KEY='your_openai_api_key_here'
   ```

## Getting Started

The main component is the `SayPlanLite` class. Here’s a simple usage example:

```python
from sayplan import SayPlan

# Initialize SayPlan with parameters
planner = SayPlanLite(graph, mode='openai', model='gpt-3.5')

# Obtain a plan for a specified task
plan = planner.get_plan(task='Close Jason\'s cabinet')

# Print the generated plan
print(plan)
```


### Initialization Parameters

- `graph`: A graph representation of the 3D environment.
- `mode`: Interaction mode, can be either 'openai' or 'ollama'.
- `model`: The model to use, like 'gpt-3.5' for OpenAI.
