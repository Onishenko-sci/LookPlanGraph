FROM aibasel/downward  

# Install Python and pip  
RUN apt update && apt install -y python3 python3-pip python3-venv git

# Create and activate a virtual environment  
RUN python3 -m venv /venv  
ENV PATH="/venv/bin:$PATH"  

# Install OpenAI API inside the virtual environment  
RUN pip install --no-cache-dir openai backoff
RUN pip install flask requests

# Set working directory  
WORKDIR /llm-pddl  

ENTRYPOINT ["python", "server.py"]
# Default command  
#CMD ["/bin/bash"]
