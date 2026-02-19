"""
Escalation — Delegating Complex Tasks to Claude Opus

This tool handles the entire escalation flow:
1. Gather context from the index
2. Build a structured prompt
3. Send to the Anthropic API
4. Log the cost and result
5. Return Opus's response

The clerk (local LLM) decides WHEN to escalate.
This module handles HOW.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clerk.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


def register_escalation_tools(registry: ToolRegistry):
    """
    Register the escalation tool with the tool registry.
    """
    config = registry.config

    # -------------------------------------------------------------------
    # escalate_to_opus
    # -------------------------------------------------------------------
    async def handle_escalate(args: dict) -> str:
        """
        Escalate a task to Claude Opus via the Anthropic API.
        
        This builds a prompt with context and sends it to Opus.
        The clerk should only call this for complex tasks it can't handle.
        """
        import os

        task = args.get("task", "")
        context = args.get("context", "")
        instructions = args.get("instructions", "")

        if not task:
            return "Error: No task description provided for escalation."

        # Get API configuration
        api_config = config.get("models", {}).get("api", {})
        api_key = api_config.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")

        if not api_key:
            return (
                "Error: No Anthropic API key configured. "
                "Set it in config/models.toml or as ANTHROPIC_API_KEY environment variable."
            )

        # TODO: Check budget before making the call
        # budget = api_config.get("budget", {})
        # ...budget checking logic...

        # Build the prompt for Opus
        opus_messages = []

        # System message for Opus
        opus_system = (
            "You are being called by a local file management clerk to handle "
            "a complex task. The clerk has gathered context for you. "
            "Provide a thorough, professional response. "
            "Focus on the specific task requested."
        )

        # User message with task + context
        user_content = f"TASK:\n{task}\n"
        if context:
            user_content += f"\nCONTEXT:\n{context}\n"
        if instructions:
            user_content += f"\nINSTRUCTIONS:\n{instructions}\n"

        opus_messages.append({"role": "user", "content": user_content})

        try:
            # Call the Anthropic API
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)

            response = client.messages.create(
                model=api_config.get("model", "claude-opus-4-20250514"),
                max_tokens=api_config.get("max_tokens", 4096),
                system=opus_system,
                messages=opus_messages,
            )

            # Extract response text
            result_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    result_text += block.text

            # Log the escalation
            log_entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "task": task[:200],  # Truncate for logging
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "model": response.model,
                "success": True,
            }

            # Calculate approximate cost
            pricing = api_config.get("pricing", {})
            input_cost = (
                response.usage.input_tokens
                * pricing.get("input_per_million_tokens", 15.0)
                / 1_000_000
            )
            output_cost = (
                response.usage.output_tokens
                * pricing.get("output_per_million_tokens", 75.0)
                / 1_000_000
            )
            total_cost = input_cost + output_cost
            log_entry["cost_usd"] = round(total_cost, 4)

            # Write to escalation log
            log_path = Path(config["settings"]["app"]["data_dir"]) / "escalation_log.jsonl"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a") as f:
                f.write(json.dumps(log_entry) + "\n")

            logger.info(
                f"Escalation complete: {response.usage.input_tokens} in, "
                f"{response.usage.output_tokens} out, ${total_cost:.4f}"
            )

            return (
                f"[Opus Response — cost: ${total_cost:.4f}]\n\n"
                f"{result_text}"
            )

        except ImportError:
            return (
                "Error: anthropic package not installed. "
                "Install it with: pip install anthropic"
            )
        except Exception as e:
            logger.error(f"Escalation failed: {e}", exc_info=True)
            return f"Error calling Opus: {e}"

    registry.register(
        name="escalate_to_opus",
        description=(
            "Escalate a complex task to Claude Opus via API. "
            "Use this when the task requires creative writing, complex analysis, "
            "code generation, or deep reasoning that is beyond your capabilities. "
            "Always describe the task clearly and include relevant context."
        ),
        parameters={
            "type": "object",
            "properties": {
                "task": {
                    "type": "string",
                    "description": "Clear description of what needs to be done",
                },
                "context": {
                    "type": "string",
                    "description": "Relevant file contents or information for the task",
                },
                "instructions": {
                    "type": "string",
                    "description": "Specific format or style instructions for the response",
                },
            },
            "required": ["task"],
        },
        handler=handle_escalate,
    )
