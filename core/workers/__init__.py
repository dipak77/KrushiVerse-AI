"""Automated worker modules for the Mini factory DAG."""

from core.workers.base import BaseWorker, WORKER_REGISTRY, get_worker, list_workers
from core.workers import base  # noqa: F401
from core.workers import registry  # noqa: F401 — side-effect: register all workers
from core.workers import ingest  # noqa: F401
from core.workers import quality  # noqa: F401
from core.workers import standardize  # noqa: F401
from core.workers import analyze  # noqa: F401
from core.workers import qa_synth  # noqa: F401
from core.workers import kg_build  # noqa: F401
from core.workers import token  # noqa: F401
from core.workers import pretrain  # noqa: F401

__all__ = ["BaseWorker", "WORKER_REGISTRY", "get_worker", "list_workers"]
