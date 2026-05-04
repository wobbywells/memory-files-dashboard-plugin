"""memory-files dashboard plugin.

This plugin's runtime UI/backend entrypoints are under dashboard/.
register() is a no-op so Hermes directory-plugin loader accepts it.
"""

from __future__ import annotations


def register(ctx):
    # Dashboard assets are discovered by Hermes dashboard plugin loader.
    # No CLI tools/hooks/commands are registered here.
    return None
