"""Explicit, offline postprocessing of reviewed evidence; no model execution."""
from .sapiens_v7_pipeline import evaluate
from .sapiens_v7_uncertainty import assess
from .sapiens_v7_science import protocol, audit


def evaluate_reviewed(question, raw, requirements, evidence, quantity_fields, *, allow_percent=False):
    """Use the real repository inspector, not an injected external inspector.

    The reviewed evidence and mapping must originate outside the model.
    A candidate is not a semantic proof, neural improvement or release approval.
    """
    from .sapiens_indexed import inspect
    return evaluate(question, raw, requirements, evidence, quantity_fields, inspect,
                    allow_percent=allow_percent)


__all__ = ['evaluate_reviewed', 'assess', 'protocol', 'audit']
