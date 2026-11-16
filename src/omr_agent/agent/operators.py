"""Executable C2 actions exported from the shared rule registry, with audit logs."""
from omr_agent.rules.registry import REGISTRY


def apply_operator(abc,rule_id):
    if rule_id not in REGISTRY:
        raise ValueError(f'Unknown rule: {rule_id}')
    return REGISTRY[rule_id].repair(abc)
