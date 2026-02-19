"""
Tool Registry — Central Registration and Execution of Tools

The ToolRegistry serves two purposes:
1. Provides tool DEFINITIONS to the LLM (so it knows what's available)
2. EXECUTES tool calls when the LLM requests them

Each tool is a Python function decorated with metadata that describes
its name, parameters, and purpose. The registry collects these and
formats them for the Ollama API.

IMPORTANT: All tool execution goes through the registry,
which means all permission checks happen in one place.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from clerk.core.permissions import PermissionManager
    from clerk.index.store import IndexStore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Tool Definition Format
# ---------------------------------------------------------------------------
# Ollama expects tools in this format:
#
# {
#     "type": "function",
#     "function": {
#         "name": "tool_name",
#         "description": "What the tool does",
#         "parameters": {
#             "type": "object",
#             "properties": {
#                 "param_name": {
#                     "type": "string",
#                     "description": "What this param is"
#                 }
#             },
#             "required": ["param_name"]
#         }
#     }
# }


class ToolRegistry:
    """
    Central registry for all tools available to the Brain.
    
    Handles:
    - Collecting tool definitions for the LLM
    - Executing tool calls with permission checks
    - Logging all tool executions
    
    Parameters
    ----------
    permissions : PermissionManager
        For checking permissions before tool execution
    index : IndexStore
        For tools that interact with the file index
    config : dict
        Full application config (for escalation tool to access API settings)
    """

    def __init__(self, permissions: PermissionManager, index: IndexStore, config: dict):
        self.permissions = permissions
        self.index = index
        self.config = config
        self._tools: dict[str, dict] = {}       # name → definition
        self._handlers: dict[str, Callable] = {} # name → async function

        # Register all built-in tools
        self._register_builtin_tools()

    def _register_builtin_tools(self):
        """Register all built-in tools from the tools module."""
        from clerk.tools.file_ops import register_file_tools
        from clerk.tools.index import register_index_tools
        from clerk.tools.escalate import register_escalation_tools

        register_file_tools(self)
        register_index_tools(self)
        register_escalation_tools(self)

        logger.info(f"Registered {len(self._tools)} tools")

    def register(
        self,
        name: str,
        description: str,
        parameters: dict,
        handler: Callable,
    ):
        """
        Register a new tool.
        
        Parameters
        ----------
        name : str
            Unique tool name (used by the LLM to call it)
        description : str
            What the tool does (shown to the LLM)
        parameters : dict
            JSON Schema of the tool's parameters
        handler : Callable
            Async function that executes the tool.
            Signature: async def handler(args: dict) -> str
        """
        self._tools[name] = {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": parameters,
            },
        }
        self._handlers[name] = handler
        logger.debug(f"Registered tool: {name}")

    def get_definitions(self) -> list[dict]:
        """
        Get all tool definitions in Ollama format.
        
        Returns a list of tool definitions that can be sent
        directly to the Ollama /api/chat endpoint.
        """
        return list(self._tools.values())

    async def execute(self, name: str, args: dict) -> str:
        """
        Execute a tool by name with the given arguments.
        
        This is the single entry point for ALL tool execution.
        Every call is logged.
        
        Parameters
        ----------
        name : str
            The tool name (must match a registered tool)
        args : dict
            The arguments to pass to the tool handler
            
        Returns
        -------
        str
            The result of the tool execution (always a string,
            so the LLM can read it)
        """
        if name not in self._handlers:
            logger.warning(f"Unknown tool called: {name}")
            return f"Error: Unknown tool '{name}'"

        logger.info(f"Executing tool: {name} with args: {args}")

        try:
            result = await self._handlers[name](args)
            logger.info(f"Tool {name} completed successfully")
            return str(result)

        except PermissionError as e:
            logger.warning(f"Tool {name} permission denied: {e}")
            return f"Permission denied: {e}"

        except FileNotFoundError as e:
            logger.warning(f"Tool {name} file not found: {e}")
            return f"File not found: {e}"

        except Exception as e:
            logger.error(f"Tool {name} failed: {e}", exc_info=True)
            return f"Error executing {name}: {e}"
