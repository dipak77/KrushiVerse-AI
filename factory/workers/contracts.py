"""Phase 7 Wave B — worker readiness catalog + WorkerResult v2 contract."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class WorkerReadiness(str, Enum):
    """How complete the factory adapter is."""

    READY = "ready"  # production-grade path
    PARTIAL = "partial"  # works but limited / adapter
    STUB = "stub"  # not implemented — must BLOCKED, never fake COMPLETED


class StageStatus(str, Enum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"  # idempotent re-run


@dataclass
class WorkerResultV2:
    """Typed stage result (serialized to stages/<task_id>.json)."""

    ok: bool
    status: str  # COMPLETED | FAILED | BLOCKED | SKIPPED
    message: str = ""
    artifacts: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    dry_run: bool = False
    readiness: str | None = None
    skipped: bool = False

    def to_tuple(self) -> tuple[bool, list[str], dict[str, Any], str]:
        """Legacy execute() tuple: (ok, artifacts, metrics, message)."""
        metrics = dict(self.metrics)
        metrics["_status"] = self.status
        metrics["_error_code"] = self.error_code
        metrics["_readiness"] = self.readiness
        metrics["_skipped"] = self.skipped
        return self.ok, list(self.artifacts), metrics, self.message

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def completed(
        message: str = "ok",
        *,
        artifacts: list[str] | None = None,
        metrics: dict[str, Any] | None = None,
        dry_run: bool = False,
        readiness: str | None = None,
    ) -> "WorkerResultV2":
        return WorkerResultV2(
            ok=True,
            status=StageStatus.COMPLETED.value,
            message=message,
            artifacts=artifacts or [],
            metrics=metrics or {},
            dry_run=dry_run,
            readiness=readiness,
        )

    @staticmethod
    def failed(
        message: str,
        *,
        error_code: str = "WORKER_FAILED",
        metrics: dict[str, Any] | None = None,
        dry_run: bool = False,
        readiness: str | None = None,
    ) -> "WorkerResultV2":
        return WorkerResultV2(
            ok=False,
            status=StageStatus.FAILED.value,
            message=message,
            artifacts=[],
            metrics=metrics or {},
            error_code=error_code,
            dry_run=dry_run,
            readiness=readiness,
        )

    @staticmethod
    def blocked(
        reason: str,
        *,
        error_code: str = "WORKER_BLOCKED",
        readiness: str = WorkerReadiness.STUB.value,
        dry_run: bool = False,
        metrics: dict[str, Any] | None = None,
    ) -> "WorkerResultV2":
        return WorkerResultV2(
            ok=False,
            status=StageStatus.BLOCKED.value,
            message=reason,
            artifacts=[],
            metrics=metrics or {"blocked_reason": reason},
            error_code=error_code,
            dry_run=dry_run,
            readiness=readiness,
        )

    @staticmethod
    def skipped(
        message: str = "already completed (idempotent)",
        *,
        artifacts: list[str] | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> "WorkerResultV2":
        return WorkerResultV2(
            ok=True,
            status=StageStatus.SKIPPED.value,
            message=message,
            artifacts=artifacts or [],
            metrics=metrics or {},
            skipped=True,
            error_code=None,
        )


# Catalog: factory worker name → readiness + notes
# STUB workers must never report fake COMPLETED on real execute.
WORKER_CATALOG: dict[str, dict[str, Any]] = {
    "data": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "data_worker",
        "notes": "Adapter to core lake sprint4 pipeline",
    },
    "quality": {
        "readiness": WorkerReadiness.READY.value,
        "module": "quality_worker",
        "notes": "factory.data_ops quality path",
    },
    "tokenizer": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "tokenizer_worker",
        "notes": "Adapter W-TOKEN",
    },
    "knowledge": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "knowledge_worker",
        "notes": "KG build adapter",
    },
    "training": {
        "readiness": WorkerReadiness.READY.value,
        "module": "training_worker",
        "notes": "18M Pro / v2 pretrain+SFT",
    },
    "synthetic": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "synthetic_worker",
        "notes": "Synthetic QA adapter",
    },
    "retrieval": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "retrieval_worker",
        "notes": "Retrieval adapter",
    },
    "eval": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "eval_worker",
        "notes": "W-EVAL adapter; may fail without gold harness",
    },
    "safety": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "safety_worker",
        "notes": "Safety checks adapter",
    },
    "quant": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "quant_worker",
        "notes": "Quant adapter",
    },
    "tester": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "tester_worker",
        "notes": "Bulk tester adapter",
    },
    "deploy": {
        "readiness": WorkerReadiness.PARTIAL.value,
        "module": "deploy_worker",
        "notes": "Deploy package adapter",
    },
    "register": {
        "readiness": WorkerReadiness.READY.value,
        "module": "register_worker",
        "notes": "Registry + artifacts",
    },
    "gate": {
        "readiness": WorkerReadiness.READY.value,
        "module": "gate_worker",
        "notes": "Pre-promote gates",
    },
    "promote": {
        "readiness": WorkerReadiness.READY.value,
        "module": "promote_worker",
        "notes": "Registry promote",
    },
    "feedback": {
        "readiness": WorkerReadiness.READY.value,
        "module": "feedback_worker",
        "notes": "Feedback harvest",
    },
    "delta": {
        "readiness": WorkerReadiness.READY.value,
        "module": "delta_worker",
        "notes": "SFT delta builder",
    },
    "continuous_sft": {
        "readiness": WorkerReadiness.READY.value,
        "module": "continuous_sft_worker",
        "notes": "Light SFT / LoRA continuous",
    },
    "compare": {
        "readiness": WorkerReadiness.READY.value,
        "module": "compare_worker",
        "notes": "Compare vs production",
    },
    "rag_refresh": {
        "readiness": WorkerReadiness.READY.value,
        "module": "rag_refresh_worker",
        "notes": "RAG index refresh",
    },
}


def catalog_entry(worker_name: str) -> dict[str, Any]:
    return dict(
        WORKER_CATALOG.get(
            worker_name,
            {
                "readiness": WorkerReadiness.STUB.value,
                "module": None,
                "notes": "Unknown worker — BLOCKED",
            },
        )
    )


def is_stub(worker_name: str) -> bool:
    return catalog_entry(worker_name).get("readiness") == WorkerReadiness.STUB.value
