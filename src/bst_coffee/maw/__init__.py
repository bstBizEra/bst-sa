"""MAW (Multi-Agent Workflow) OS — controller package.

Public surface: the pure decision core. The IO shell (state reader / dispatcher)
lands in a separate issue and is intentionally absent here.
"""

from bst_coffee.maw.controller import Action, MawState, next_action

__all__ = ["Action", "MawState", "next_action"]
