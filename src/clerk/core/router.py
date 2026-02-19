"""
Router — Decision Logic for Local vs. Escalation

This module contains helper logic for deciding whether a task
should be handled locally or escalated to Opus.

NOTE: The actual decision is made by the local LLM (Brain)
based on its system prompt. This module provides utility functions
that the Brain or tools can use for structured decision-making.

In v0.1, the routing is simple: the LLM decides based on its prompt.
In future versions, this could include:
- Task classification heuristics
- Complexity scoring
- Historical success rates for task types
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class TaskComplexity(Enum):
    """
    Classification of task complexity.
    
    TRIVIAL  — simple file operation, no reasoning needed
    SIMPLE   — straightforward task, local LLM can handle
    MODERATE — might need escalation, depends on details
    COMPLEX  — definitely needs escalation to Opus
    """
    TRIVIAL = "trivial"
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


@dataclass
class RoutingDecision:
    """
    The result of a routing analysis.
    
    handle_locally: whether the task can be handled by the local model
    complexity: estimated complexity level
    reason: why this routing was chosen
    suggested_tools: which tools would be used if handled locally
    estimated_opus_tokens: rough estimate if escalation is needed
    """
    handle_locally: bool
    complexity: TaskComplexity
    reason: str
    suggested_tools: list[str] | None = None
    estimated_opus_tokens: int | None = None


# ---------------------------------------------------------------------------
# Task Type Keywords
# ---------------------------------------------------------------------------
# These are used for simple heuristic classification.
# The LLM does the real decision-making, but these help
# with cost estimation and logging.

LOCAL_TASK_KEYWORDS = [
    "list", "show", "move", "rename", "create", "delete",
    "find", "search", "index", "status", "help",
    "what files", "where is", "how many",
]

ESCALATION_TASK_KEYWORDS = [
    "write", "draft", "compose", "analyze", "compare",
    "summarize", "explain", "review", "generate", "code",
    "translate", "rewrite", "improve", "design", "plan",
    "brainstorm", "categorize", "organize by content",
]


def estimate_complexity(user_message: str) -> TaskComplexity:
    """
    Quick heuristic estimate of task complexity based on keywords.
    
    This is NOT the actual routing decision — the LLM makes that.
    This is used for cost estimation and logging.
    
    Parameters
    ----------
    user_message : str
        The user's raw message
    
    Returns
    -------
    TaskComplexity
        Estimated complexity level
    """
    message_lower = user_message.lower()

    # Check for escalation keywords
    escalation_score = sum(
        1 for kw in ESCALATION_TASK_KEYWORDS if kw in message_lower
    )
    local_score = sum(
        1 for kw in LOCAL_TASK_KEYWORDS if kw in message_lower
    )

    if escalation_score >= 2:
        return TaskComplexity.COMPLEX
    elif escalation_score == 1 and local_score == 0:
        return TaskComplexity.MODERATE
    elif local_score > 0:
        return TaskComplexity.SIMPLE
    else:
        return TaskComplexity.SIMPLE  # Default to local

    logger.debug(
        f"Complexity estimate: {user_message[:50]}... → "
        f"local={local_score}, escalation={escalation_score}"
    )
