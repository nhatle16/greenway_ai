import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.store.sqlite.aio import AsyncSqliteStore
from langgraph.types import Command
from pydantic import BaseModel, Field

from src.agent import root_agent
from src.tools.carbon import _compare_impl
from src.tools.state_tools import load_facts

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)

# Conversations and long-term facts; git ignores it
# shortcut: one file for one server, and old conversations are never pruned; use Postgres when running several servers
DB_PATH = Path(__file__).parent / "src" / "data" / "memory.sqlite"

agent = root_agent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Open the memory database while the server runs."""
    global agent
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with (
        AsyncSqliteSaver.from_conn_string(str(DB_PATH)) as checkpointer,
        AsyncSqliteStore.from_conn_string(str(DB_PATH)) as store,
    ):
        await checkpointer.setup()
        await store.setup()
        # `langgraph dev` supplies its own persistence, so only the FastAPI copy gets this one
        agent = root_agent.copy(update={"checkpointer": checkpointer, "store": store})
        yield


# Initialize the FastAPI application
app = FastAPI(
    title="Greenway AI Agent API",
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS Middleware to allow requests from local frontend clients
app.add_middleware(
    CORSMiddleware,
    # The Vite dev proxy calls same-origin; this only covers direct calls from the dev server. No cookies are used, so no credentials
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, examples=["What's the weather in Saskatoon?"])
    thread_id: str | None = Field(default=None, description="Optional thread/session ID for multi-turn conversation history")
    # shortcut: the client picks its own id with no login, so it only separates users, it doesn't authenticate them; derive it from auth once there is any
    user_id: str = Field(default="default_user", min_length=1, max_length=64, description="Whose long-term facts to read and save")

class ChatResponse(BaseModel):
    response: str = Field(..., min_length=1, examples=["The weather in Saskatoon is ..."])
    thread_id: str | None = Field(default=None, description="New thread/session ID if a new one was created")


# Define a health check route
@app.get("/health")
async def health_check():
    """Health check endpoint to verify backend server status."""
    return {
        "status": "ok",
        "service": "greenway_ai",
        "version": "1.0.0"
    }


# A plain def: the comparison makes blocking HTTP calls, so FastAPI runs it in a worker thread
@app.get("/api/routes/compare")
def compare_routes(
    origin: str = Query(min_length=1, max_length=200),
    destination: str = Query(min_length=1, max_length=200),
):
    """Map view search: the same comparison the agent's tool runs, without calling the model."""
    result = _compare_impl(origin, destination)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.get("/api/threads/{thread_id}/state")
async def thread_state(thread_id: str, user_id: str = Query(default="default_user", min_length=1, max_length=64)):
    """Trip panel data: the thread's trip context plus the user's long-term facts."""
    snapshot = await agent.aget_state({"configurable": {"thread_id": thread_id}})
    values = snapshot.values or {}
    return {
        **{key: values.get(key) for key in ("user_location", "preferences", "active_trip", "weather_context")},
        "facts": await load_facts(agent.store, user_id),
    }


@app.delete("/api/threads/{thread_id}", status_code=204)
async def delete_thread(thread_id: str) -> None:
    """Erase a conversation from disk. Long-term facts stay."""
    await agent.checkpointer.adelete_thread(thread_id)


@app.post("/api/chat/sync")
async def chat_sync(request: ChatRequest) -> ChatResponse:
    """Synchronous endpoint for single-turn chat requests with no streaming"""
    # A checkpointer needs a thread id, so start a new thread when none is given
    thread_id = request.thread_id or str(uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    try:
        # Run the agent asynchronously
        result = await agent.ainvoke(
            {"messages": [("user", request.message)]},
            config=config,
            context={"user_id": request.user_id},
        )
    except Exception:
        logger.exception("Agent sync call failed")
        raise HTTPException(status_code=500, detail="Something went wrong. Please try again.") from None

    # Get final response from the last message in thread
    last_message = result["messages"][-1]
    response_text = getattr(last_message, "text", "")

    return ChatResponse(response=response_text, thread_id=thread_id)

@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """Streaming endpoint yielding Server-Sent Events (SSE) token-by-token."""
    # A checkpointer needs a thread id, so start a new thread when none is given
    thread_id = request.thread_id or str(uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    async def event_generator():
        try:
            # Send initial metadata chunk with the active thread_id
            init_payload = json.dumps({"type": "meta", "thread_id": thread_id})
            yield f"data: {init_payload}\n\n"
            
            async for event in agent.astream_events(
                {"messages": [("user", request.message)]},
                config=config,
                context={"user_id": request.user_id},
                version="v2"
            ):
                kind = event.get("event")
                
                # Stream raw LLM text tokens
                if kind == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk")  # extract message chunk
                    if chunk and hasattr(chunk, "content"):     # extract content
                        content = chunk.content
                        text_content = ""
                        if isinstance(content, str):            # content is a plain string
                            text_content = content
                        elif isinstance(content, list):         # content is a list of 
                            parts = []
                            for block in content:
                                if isinstance(block, str):      # the item is a plain string
                                    parts.append(block)
                                # the item is a block dict
                                elif isinstance(block, dict) and block.get("type") == "text":
                                    parts.append(block.get("text", ""))
                                elif isinstance(block, dict) and "text" in block:
                                    parts.append(str(block["text"]))
                            text_content = "".join(parts)       # combining text blocks into a single string

                        if text_content:
                            payload = json.dumps({"type": "stream", "content": text_content})
                            yield f"data: {payload}\n\n"
                            await asyncio.sleep(0)  # flush control back to event loop
                
                # Stream tool execution
                elif kind == "on_tool_start":
                    tool_input = event.get("data", {}).get("input")
                    payload = json.dumps({
                        "type": "tool_start",
                        "tool": event.get("name"),
                        "run_id": event.get("run_id"),  # pairs this start with its tool_end
                        "input": str(tool_input) if tool_input is not None else None
                    })
                    yield f"data: {payload}\n\n"
                    
                elif kind == "on_tool_end":
                    tool_output = event.get("data", {}).get("output")
                    if isinstance(tool_output, Command):
                        # State-saving tools return a Command: show only its message, not the state it saves
                        tool_output = ((tool_output.update or {}).get("messages") or [None])[-1]
                    output_str = getattr(tool_output, "content", str(tool_output)) if tool_output is not None else None
                    payload = json.dumps({
                        "type": "tool_end",
                        "tool": event.get("name"),
                        "run_id": event.get("run_id"),
                        "output": output_str
                    })
                    yield f"data: {payload}\n\n"
                    
            done_payload = json.dumps({"type": "done", "thread_id": thread_id})
            yield f"data: {done_payload}\n\n"
                
        except Exception:
            # Full details stay in server logs; the client gets a generic message
            logger.exception("Agent stream failed")
            error_payload = json.dumps({"type": "error", "detail": "Something went wrong. Please try again."})
            yield f"data: {error_payload}\n\n"
        
    return StreamingResponse(event_generator(), media_type="text/event-stream")
