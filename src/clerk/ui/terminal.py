"""
Terminal UI — Rich-based Terminal Interface

This is Clerk's user interface for Phase 1.
It provides a clean terminal experience with:
- Colored output
- Status indicators
- Input prompt with history
- Formatted tool call reporting

Uses the `rich` library for beautiful terminal output.

Future phases may add:
- Textual TUI (full terminal app with panels)
- Tauri desktop wrapper
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clerk.core.brain import Brain

logger = logging.getLogger(__name__)


class TerminalUI:
    """
    Terminal-based user interface for Clerk.
    
    Provides a simple input/output loop with formatted output.
    
    Parameters
    ----------
    brain : Brain
        The Brain instance to process messages through
    config : dict
        The [settings] section from settings.toml
    """

    def __init__(self, brain: Brain, config: dict):
        self.brain = brain
        self.config = config
        self.prompt = config.get("ui", {}).get("prompt", "clerk>")
        self.show_costs = config.get("ui", {}).get("show_cost_estimates", True)

    def run(self):
        """
        Start the main UI loop.
        
        This is a synchronous wrapper around the async loop.
        It runs until the user types 'exit' or 'quit'.
        """
        asyncio.run(self._async_loop())

    async def _async_loop(self):
        """
        The main async input/output loop.
        
        1. Show prompt
        2. Get user input
        3. Process through Brain
        4. Display result
        5. Repeat
        """
        try:
            from rich.console import Console
            from rich.panel import Panel
            from rich.text import Text
            console = Console()
            use_rich = True
        except ImportError:
            console = None
            use_rich = False
            print("(Install 'rich' for a better terminal experience)")

        # Welcome message
        if use_rich:
            console.print(Panel(
                "[bold]Clerk[/bold] — Local File Management Assistant\n"
                "Type [bold green]help[/bold green] for commands, "
                "[bold red]exit[/bold red] to quit.",
                title="Welcome",
                border_style="blue",
            ))
        else:
            print("=" * 50)
            print("Clerk — Local File Management Assistant")
            print("Type 'help' for commands, 'exit' to quit.")
            print("=" * 50)

        # Main loop
        while True:
            try:
                # Get input
                if use_rich:
                    user_input = console.input(f"\n[bold cyan]{self.prompt}[/bold cyan] ")
                else:
                    user_input = input(f"\n{self.prompt} ")

                user_input = user_input.strip()

                # Handle special commands
                if not user_input:
                    continue

                if user_input.lower() in ("exit", "quit", "q"):
                    print("Goodbye.")
                    break

                if user_input.lower() == "clear":
                    self.brain.clear_history()
                    print("Conversation history cleared.")
                    continue

                if user_input.lower() == "help":
                    self._show_help(console if use_rich else None)
                    continue

                # Process through Brain
                if use_rich:
                    with console.status("[bold green]Thinking..."):
                        response = await self.brain.process(user_input)
                else:
                    print("Thinking...")
                    response = await self.brain.process(user_input)

                # Display result
                if response.error:
                    if use_rich:
                        console.print(f"[bold red]Error:[/bold red] {response.error}")
                    else:
                        print(f"Error: {response.error}")

                if response.tool_calls_made:
                    tools_str = ", ".join(response.tool_calls_made)
                    if use_rich:
                        console.print(f"[dim]Tools used: {tools_str}[/dim]")
                    else:
                        print(f"[Tools used: {tools_str}]")

                if response.escalated and use_rich:
                    console.print("[bold yellow]⬆ Escalated to Opus[/bold yellow]")

                # Print the response
                if use_rich:
                    console.print(Panel(response.text, border_style="green"))
                else:
                    print(f"\n{response.text}")

            except KeyboardInterrupt:
                print("\nUse 'exit' to quit.")
                continue

            except EOFError:
                print("\nGoodbye.")
                break

    def _show_help(self, console=None):
        """Show help information."""
        help_text = """
Commands:
  help    — Show this help message
  clear   — Clear conversation history
  exit    — Quit Clerk

You can ask Clerk to:
  • List files in a directory
  • Read file contents
  • Create new files
  • Move or rename files
  • Search the file index
  • Escalate complex tasks to Opus

Examples:
  "List the files in D:/projects"
  "Read D:/notes/todo.txt"
  "Move D:/old/report.md to D:/archive/report.md"
  "Search the index for meeting notes"
  "Help me write a project proposal" (escalates to Opus)
"""
        if console:
            from rich.panel import Panel
            console.print(Panel(help_text.strip(), title="Help", border_style="blue"))
        else:
            print(help_text)
