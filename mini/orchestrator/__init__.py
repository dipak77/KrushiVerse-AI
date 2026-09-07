"""Compatibility shim: mini.orchestrator -> core.orchestrator."""
from core.orchestrator.dag import PIPELINES, describe_factory, run_pipeline

__all__ = ["PIPELINES", "describe_factory", "run_pipeline"]
