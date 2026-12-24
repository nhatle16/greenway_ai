# Greenway AI: Optimal Route Navigation Agent

Greenway AI is an AI-powered agent application designed to search for and navigate the most optimal routes based on provided data. Built on top of **LangChain** and **LangGraph**, it utilizes stateful state management and tools to dynamically process environmental and routing parameters.

> **Project Status**: A working prototype for local use. It has no login or rate limits yet, so don't put it online as is.

---

## Features

- **Stateful Routing Agent**: Leverages LangChain for complex, stateful multi-turn routing decisions.
- **Dynamic Data Tools**: Uses Model Context Protocol (MCP) and LangChain tools to integrate external data.
- **Optimal Route Navigation**: Evaluates input parameters to compute the most optimal route.
- **Long-Term Memory**: The FastAPI server keeps conversations and facts about each user in `src/data/memory.sqlite`. Stop the server and delete `src/data/memory.sqlite*` to reset it.
- **Local Visualization & Debugging**: Fully compatible with LangGraph Studio for interactive graph visualization.

---

## Directory Structure Overview

Current project structure:
```text
├── README.md
├── main.py                            # FastAPI backend used by the web app
├── langgraph.json                     # LangGraph CLI configuration
├── pyproject.toml                     # Python project and dependencies
├── uv.lock                            # Exact dependency versions
├── frontend                           # React web app: map and chatbot
├── src
│   ├── agent.py                       # Agent definition
│   ├── state.py                       # State schema
│   ├── prompts/root                   # Agent's prompts
│   ├── tools                          # Agent's tools: routes, CO2, flights, weather, memory
│   └── data                           # Saved conversations and facts (created on first run)
└── tests                              # Backend tests
```
---

## Prerequisites

To run this application locally, ensure you have the following installed:

1. **[uv](https://docs.astral.sh/uv/)**, which also installs the right Python version for you
2. **Node.js 22** or newer

---

## Local Installation

### 1. Clone the Repository
Clone the repository and navigate into the project directory:
```bash
git clone https://github.com/nhatle16/greenway_ai.git
cd greenway_ai
```

### 2. Install Dependencies
```bash
uv sync --extra dev
npm --prefix frontend install
```

---

## Configuration & Environment Variables

Create a `.env` file in the root directory of the project to configure your agent's API keys and environment variables:

```ini
# Gemini through Google Cloud Vertex AI
GOOGLE_GENAI_USE_VERTEXAI=true
GOOGLE_CLOUD_PROJECT=your_google_cloud_project_id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_APPLICATION_CREDENTIALS=/path/to/your/service-account.json

# External Application API Keys
TAVILY_API_KEY=your_tavily_api_key_here
DUFFEL_API_KEY=your_duffel_api_key_here
GOOGLE_MAPS_SERVER_KEY=your_google_maps_platform_api_key_here

# LangSmith tracing (optional): set to true to record every chat, including what users type, in LangSmith
LANGCHAIN_TRACING_V2=false
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
LANGCHAIN_API_KEY=your_langsmith_api_key_here
LANGCHAIN_PROJECT=greenway_ai
LANGSMITH_DEPLOYMENT_NAME='greenway-ai'
```

You can get API keys from these links:
- [Tavily API Platform](https://app.tavily.com/home)
- [Duffel](https://app.duffel.com/)
- [Google Maps Platform](https://mapsplatform.google.com/)
- [LangSmith](https://smith.langchain.com)
---

## Running the App

Use two terminals, both starting in the project folder.

Backend:
```bash
uv run uvicorn main:app --port 8000
```

Frontend:
```bash
npm --prefix frontend run dev
```

Then open http://localhost:5173.

To run the tests:
```bash
uv run pytest
npm --prefix frontend test
```

---

## Running with LangGraph CLI

The LangGraph CLI reads the `langgraph.json` configuration to package and run your stateful graph locally. This is optional: it is for debugging the agent, and it doesn't use the web app or its saved memory.

### 1. Start the Local Development Server
Launch the LangGraph development server using the following command:
```bash
uv run langgraph dev
```
*Note: If you are using an older version of the CLI, you can also use `langgraph up`.*

### 2. Testing and Visualizing in LangGraph Studio
Once the server is running, it will output a local URL (typically `http://localhost:2024` or similar).

1. Open **[LangGraph Studio](https://smith.langchain.com/studio)** in your browser or launch the LangGraph Studio Desktop application.
2. Connect to your local server by pointing it to your project directory or the running local URL.
3. In the Studio interface, you can:
   - Input custom route data to see how the agent navigates it.
   - Inspect the exact execution state, active nodes, and tool calls.
   - Debug stateful transitions interactively.
  
## Web-based Chat Interface
Don't want to use a CLI/Terminal to interact with the agent? You can try the pre-built Agent Chat UI by going to [agentchat.vercel.app](https://agentchat.vercel.app/) and configure as follows:

1. Run a local LangGraph agent server using `langgraph dev` or deploy one to LangGraph Cloud.
2. Open the web app by going to [agentchat.vercel.app](https://agentchat.vercel.app/).
3. Configure the connection:
   - Set the deployment URL to `http://localhost:2024` for local development or your hosted LangGraph deployment endpoint.
   - Set to the identifier defined in your langgraph.json configuration file to `Graph ID`.
   - LangSmith API Key (optional): the API key is required if you need to authenticate requests sent to protected LangGraph servers or deployments.
4. Click `Continue` to proceed to the chat UI.
