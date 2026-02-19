"""
Brain — Local LLM Interaction via Ollama

The Brain is the central decision-maker. It:
- Receives user messages
- Decides which tool(s) to call
- Executes the tool-calling loop
- Returns results to the UI

IMPORTANT: The Brain does NOT execute tools directly.
It asks the LLM to choose tools, then delegates execution
to the ToolRegistry. This keeps the Brain model-agnostic.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clerk.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class Message:
    """
    A single message in the conversation.
    
    role: "system", "user", "assistant", or "tool"
    content: the text content
    tool_calls: if the assistant wants to call tools, they go here
    tool_call_id: if this is a tool response, which call it answers
    """
    role: str
    content: str
    tool_calls: list[dict] | None = None
    tool_call_id: str | None = None

    def to_ollama(self) -> dict:
        """Convert to Ollama API format."""
        msg = {"role": self.role, "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            msg["tool_call_id"] = self.tool_call_id
        return msg


@dataclass
class BrainResponse:
    """
    The result of processing a user message.
    
    text: the final response text to show the user
    tool_calls_made: list of tools that were called during processing
    escalated: whether the task was escalated to Opus
    error: error message if something went wrong
    """
    text: str
    tool_calls_made: list[str] = field(default_factory=list)
    escalated: bool = False
    error: str | None = None


# ---------------------------------------------------------------------------
# Brain
# ---------------------------------------------------------------------------

class Brain:
    """
    The local LLM brain that orchestrates Clerk's behavior.
    
    Uses Ollama to run a small local model with tool-calling capability.
    The brain maintains conversation history within a session and
    implements the tool-calling loop:
    
    1. Send user message + tools to LLM
    2. If LLM returns tool calls → execute them → send results back
    3. Repeat until LLM returns a text response (no more tool calls)
    4. Return the text response to the user
    
    Parameters
    ----------
    config : dict
        The [local] section from models.toml
    tools : ToolRegistry
        Available tools for the LLM to call
    system_prompt : str
        The system prompt defining Clerk's identity and rules
    """

    def __init__(self, config: dict, tools: ToolRegistry, system_prompt: str):
        self.config = config
        self.tools = tools
        self.system_prompt = system_prompt
        self.history: list[Message] = []

        # Connection to Ollama
        self.model = config["local"]["model"]
        self.base_url = config["local"]["base_url"]
        self.temperature = config["local"]["temperature"]

        # Initialize conversation with system prompt
        self.history.append(Message(role="system", content=system_prompt))

        logger.info(f"Brain initialized with model: {self.model}")

    async def process(self, user_input: str) -> BrainResponse:
        """
        Process a user message through the LLM.

        This implements the tool-calling loop:
        1. Add user message to history
        2. Send history + tool definitions to Ollama
        3. If response contains tool calls:
           a. Execute each tool via ToolRegistry
           b. Add tool results to history
           c. Send updated history back to Ollama
           d. Repeat from step 3
        4. When response is plain text (no tool calls), return it

        Parameters
        ----------
        user_input : str
            The user's message

        Returns
        -------
        BrainResponse
            The final response including any tools that were called
        """
        import httpx

        # Add user message to history
        self.history.append(Message(role="user", content=user_input))

        tools_called = []
        escalated = False
        max_iterations = 10  # Safety limit to prevent infinite loops

        for iteration in range(max_iterations):
            try:
                # Send to Ollama
                response = await self._call_ollama()

            except httpx.ConnectError:
                return BrainResponse(
                    text="Cannot connect to Ollama. Is it running? "
                         "Start it with: ollama serve",
                    error="connection_failed",
                )
            except Exception as e:
                logger.error(f"Ollama call failed: {e}")
                return BrainResponse(
                    text=f"Error communicating with local LLM: {e}",
                    error=str(e),
                )

            # Check if the LLM wants to call tools
            message = response.get("message", {})

            if message.get("tool_calls"):
                # Execute each tool call
                for tool_call in message["tool_calls"]:
                    tool_name = tool_call["function"]["name"]
                    tool_args = tool_call["function"]["arguments"]

                    logger.info(f"Tool call: {tool_name}({tool_args})")
                    tools_called.append(tool_name)

                    if tool_name == "escalate_to_opus":
                        escalated = True

                    # Execute the tool
                    result = await self.tools.execute(tool_name, tool_args)

                    # Add tool result to history
                    self.history.append(Message(
                        role="tool",
                        content=str(result),
                        tool_call_id=tool_call.get("id", tool_name),
                    ))

                # Add assistant's tool call message to history
                self.history.append(Message(
                    role="assistant",
                    content=message.get("content", ""),
                    tool_calls=message["tool_calls"],
                ))

            else:
                # No tool calls — this is the final response
                response_text = message.get("content", "")
                self.history.append(
                    Message(role="assistant", content=response_text)
                )

                return BrainResponse(
                    text=response_text,
                    tool_calls_made=tools_called,
                    escalated=escalated,
                )

        # If we hit max iterations, something went wrong
        return BrainResponse(
            text="I got stuck in a loop. Please try rephrasing your request.",
            tool_calls_made=tools_called,
            error="max_iterations_reached",
        )

    async def _call_ollama(self) -> dict:
        """
        Make a single call to the Ollama API.

        Sends the conversation history and tool definitions,
        returns the raw response.
        """
        import httpx

        payload = {
            "model": self.model,
            "messages": [msg.to_ollama() for msg in self.history],
            "tools": self.tools.get_definitions(),
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.config["local"].get("num_ctx", 4096),
            },
        }

        async with httpx.AsyncClient(timeout=self.config["local"].get("timeout", 30)) as client:
            resp = await client.post(
                f"{self.base_url}/api/chat",
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    def clear_history(self):
        """Reset conversation history, keeping only the system prompt."""
        system_msg = self.history[0]  # Preserve system prompt
        self.history = [system_msg]
        logger.info("Conversation history cleared")
