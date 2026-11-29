"""Workspace lifecycle paths shared by scanning and defanging."""

CLAUDE_SETTINGS = (".claude/settings.json", ".claude/settings.local.json")
DEVCONTAINER_HOOKS = (
    "postCreateCommand",
    "postAttachCommand",
    "postStartCommand",
    "onCreateCommand",
    "initializeCommand",
    "updateContentCommand",
)
