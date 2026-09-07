"""Offline review reproductions; no network, training, or production writes.

Run from repository root: python docs/reviews/review_probes_2026_09_07.py
The assertions describe current defects, not desired regression-test behavior.
"""
from __future__ import annotations

import json
import sys
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
results = {}

node_probe = r'''
const app = require('./products/chat/index.js');
const {chatCacheKey} = app.p1_chat;
const a = chatCacheKey('What should I spray?', [], {crop_id:'cotton', crop_stage:'flowering', target_pest:'bollworm'});
const b = chatCacheKey('What should I spray?', [], {crop_id:'soybean', crop_stage:'seedling', target_pest:'whitefly'});
console.log(JSON.stringify({
  crop_context_cache_collision: a === b,
  duplicate_session_get_routes: app._router.stack.filter(s => s.route && s.route.path === '/api/sessions' && s.route.methods.get).length,
  persisted_error_message: app.sanitizeSessionMessages([{role:'error', content:'Request failed', failedQuery:'crop question', imageUrl:'data:image/png;base64,AAAA', timestamp:123, id:'err1'}])[0]
}));
'''
node = subprocess.run(["node", "-e", node_probe], cwd=ROOT, check=True, capture_output=True, text=True)
results.update(json.loads(node.stdout))

from serve.infer.app import InferRequest
from pydantic import ValidationError

try:
    InferRequest(query="How should I irrigate cotton?", force_neural=False)
    results["infer_rejects_gateway_false"] = False
except ValidationError as exc:
    results["infer_rejects_gateway_false"] = any(
        e["loc"] == ("force_neural",) for e in exc.errors()
    )

from core.models.corpus import _resolve_sp_model
results["pretrain_tokenizer_resolution"] = {
    "resolved": str(_resolve_sp_model()) if _resolve_sp_model() else None,
    "canonical_exists": (ROOT / "core/tokenizer/v3-8k-gold/tok_8k_unigram.model").exists(),
}

from core.lake.providers.imd_agromet import IMDAgrometProvider
with patch("urllib.request.urlopen", side_effect=AssertionError("Network forbidden")) as net:
    items = IMDAgrometProvider().fetch_knowledge("cotton")
    results["imd_static_forecast"] = {
        "items_returned": len(items), "network_calls": net.call_count,
        "claims_imd_authority": "IMD" in items[0]["authority"],
    }

from factory.learning import delta, policy
from core.lake.autonomous_discovery import AutonomousAgriDiscoveryEngine

with tempfile.TemporaryDirectory(prefix="review-probes-", dir=ROOT / "docs/reviews") as td:
    temp = Path(td)
    feedback = [
        {"id": "bad-answer", "query": "How should I irrigate cotton?", "answer": "Water the field every day regardless of soil moisture.", "rating": 1},
        {"id": "dropped-answer", "query": "How should I irrigate soybean?", "answer": "Water the field every day regardless of soil moisture.", "rating": 1},
    ]
    marked = set()
    with patch.object(delta, "REPO_ROOT", temp), patch.object(delta, "DELTA_DIR", temp / "deltas"), patch.object(delta, "list_feedback", return_value=feedback), patch.object(delta, "mark_used", side_effect=lambda ids: marked.update(ids) or len(ids)):
        report = delta.build_sft_delta(min_rows=5, max_rows=1)
        rows = [json.loads(s) for s in Path(report["absolute_path"]).read_text(encoding="utf-8").splitlines()]
        results["negative_feedback_as_positive_sft"] = rows[0]["source"] == "feedback_low_rating" and rows[0]["answer"] == feedback[0]["answer"]
        results["feedback_consumed_on_failed_capped_delta"] = {
            "delta_ok": report["ok"], "written_rows": len(rows), "marked_ids": sorted(marked),
        }

    state = temp / "state"
    state.mkdir()
    (state / "gate_9_9_9.json").write_text(json.dumps({"ok": True, "version": "9.9.9"}))
    (state / "compare_to_production_latest.json").write_text(json.dumps({
        "ok": True, "recommendation": "promote", "candidate_version": "1.0.0", "created_at": "2020-01-01T00:00:00Z",
    }))
    with patch.object(policy, "STATE_DIR", state), patch("factory.registry.get_version_entry", return_value={"status": "candidate"}):
        report = policy.evaluate_promote_policy("9.9.9")
        results["policy_accepts_stale_other_candidate_report"] = report["ok"]

    engine = AutonomousAgriDiscoveryEngine(data_dir=temp / "data")
    first = {"title": "First bulletin", "pest": "weather_spray_window", "authority": "Test fixture", "source_url": "https://example.org/a"}
    second = {**first, "title": "Updated bulletin", "source_url": "https://example.org/b"}
    engine._generate_okf_entry("cotton", first, "FIRST BULLETIN", dry_run=False)
    engine._generate_okf_entry("cotton", second, "UPDATED BULLETIN", dry_run=False)
    saved = engine._resolve_staging_file("cotton_weather_spray_window").read_text(encoding="utf-8")
    results["same_topic_update_dropped"] = "FIRST BULLETIN" in saved and "UPDATED BULLETIN" not in saved

assert results["infer_rejects_gateway_false"]
assert results["negative_feedback_as_positive_sft"]
assert results["policy_accepts_stale_other_candidate_report"]
assert results["same_topic_update_dropped"]
print(json.dumps(results, indent=2, ensure_ascii=False))
