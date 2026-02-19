"""
Clerk — Main Entry Point

This is where everything starts. The main loop:
1. Load configuration
2. Connect to Ollama (local LLM)
3. Initialize the index
4. Start the UI loop
5. Process user messages through the Brain
"""

import sys
from pathlib import Path

from clerk.core.brain import Brain
from clerk.core.permissions import PermissionManager
from clerk.index.store import IndexStore
from clerk.ui.terminal import TerminalUI
from clerk.tools.registry import ToolRegistry

# ---------------------------------------------------------------------------
# Configuration Loading
# ---------------------------------------------------------------------------

def load_config() -> dict:
    """
    Load all configuration files from the config/ directory.
    
    Returns a merged dictionary with sections:
      - permissions: what Clerk can do
      - models: LLM configuration
      - settings: app settings
    
    Uses tomllib (Python 3.11+ built-in) to parse TOML files.
    """
    import tomllib

    config_dir = Path(__file__).parent.parent.parent / "config"

    config = {}
    for config_file in ["permissions.toml", "models.toml", "settings.toml"]:
        filepath = config_dir / config_file
        if filepath.exists():
            with open(filepath, "rb") as f:
                config[config_file.replace(".toml", "")] = tomllib.load(f)
        else:
            print(f"WARNING: Config file not found: {filepath}")
            sys.exit(1)

    return config


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------

def main():
    """
    Main entry point for Clerk.
    
    This function:
    1. Loads configuration from TOML files
    2. Initializes the permission system
    3. Initializes the file index
    4. Creates the tool registry (available tools for the LLM)
    5. Starts the Brain (local LLM connection)
    6. Runs the terminal UI loop
    """
    # Step 1: Load config
    print("Loading configuration...")
    config = load_config()

    # Step 2: Initialize permissions
    print("Setting up permissions...")
    permissions = PermissionManager(config["permissions"])

    # Step 3: Initialize the index
    print("Initializing index...")
    index = IndexStore(config["settings"])

    # Step 4: Create tool registry
    print("Registering tools...")
    tools = ToolRegistry(permissions=permissions, index=index, config=config)

    # Step 5: Start the Brain
    print("Connecting to local LLM...")
    brain = Brain(
        config=config["models"],
        tools=tools,
        system_prompt=config["settings"]["system_prompt"]["identity"],
    )

    # Step 6: Run the UI
    ui = TerminalUI(brain=brain, config=config["settings"])
    
    print("Clerk is ready.\n")
    ui.run()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    main()
