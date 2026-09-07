"""Prod-grace regression tests for the 96d82584 follow-up review (R1–R7, F-series).

Each test reproduces a confirmed finding with an isolated fixture: no network,
no GPU, no production weights.
"""

from products.farmer.llm.mini_bridge import _sanitize_antibiotic

_VIRUS_DX = {
    "disease": {
        "disease_id": "d21",
        "disease_identified_en": "Chilli Leaf Curl Virus (Murda / Bokadya)",
        "disease_identified_mr": "X",
    }
}
_BACT_DX = {
    "disease": {
        "disease_id": "d2",
        "disease_identified_en": "Bacterial Blight (Telya)",
        "disease_identified_mr": "Y",
    }
}


def test_r4_short_only_antibiotic_answer_never_restored():
    """R4: 'Use Streptocycline for leaf curl virus.' must not survive sanitizing."""
    text, sanitized = _sanitize_antibiotic(
        "Use Streptocycline for leaf curl virus.", _VIRUS_DX, language="en"
    )
    assert sanitized is True
    assert "Streptocycline" not in text
    assert "Streptomycin" not in text


def test_r4_mixed_answer_keeps_safe_sentences_only():
    text, sanitized = _sanitize_antibiotic(
        "Header safe intro line here ok.\n"
        "Use Streptocycline 0.5g per liter for best results.\n"
        "Neem oil 5ml per liter works well here ok.",
        _VIRUS_DX,
        language="en",
    )
    assert sanitized is True
    assert "Streptocycline" not in text
    assert "Neem oil" in text
    assert "Header safe intro" in text


def test_r4_bacterial_diagnosis_untouched():
    ans = "Use Streptocycline 0.5g plus copper 2g per liter for bacterial blight control ok."
    text, sanitized = _sanitize_antibiotic(ans, _BACT_DX, language="en")
    assert sanitized is False
    assert text == ans


def test_r4_unresolved_diagnosis_untouched():
    ans = "Use Streptocycline for whatever ails the crop here ok."
    text, sanitized = _sanitize_antibiotic(
        ans, {"disease": {"disease_id": None}}, language="en"
    )
    assert sanitized is False
    assert text == ans


# ---------------------------------------------------------------------------
# R5: feedback append/mark concurrency
# ---------------------------------------------------------------------------
def test_r5_concurrent_appends_survive_mark_used(tmp_path, monkeypatch):
    """R5: appends racing mark_used() must be serialized, never erased."""
    import threading

    import factory.learning.feedback as F

    monkeypatch.setattr(F, "FEEDBACK_DIR", tmp_path)
    monkeypatch.setattr(F, "FEEDBACK_PATH", tmp_path / "feedback.jsonl")
    monkeypatch.setattr(F, "ADMISSIONS_PATH", tmp_path / "adm.jsonl")

    ids: set[str] = set()
    guard = threading.Lock()
    errors: list[str] = []

    def worker(k: int) -> None:
        try:
            for i in range(10):
                r = F.append_feedback(
                    query=f"q-{k}-{i} padding text here",
                    answer="a sufficiently long answer text here",
                )
                with guard:
                    ids.add(r["id"])
        except Exception as exc:  # pragma: no cover - must not happen
            with guard:
                errors.append(repr(exc))

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(4)]
    for t in threads:
        t.start()
    for _ in range(10):
        F.mark_used({"no-such-id"})
    for t in threads:
        t.join()

    assert not errors
    F.mark_used(set(ids))
    got = {r["id"] for r in F.list_feedback(limit=1000)}
    assert ids <= got, f"lost {len(ids - got)} records"
    assert all(r.get("used_in_delta") for r in F.list_feedback(limit=1000))


def test_r5_admissions_ledger_appends_under_lock(tmp_path, monkeypatch):
    import factory.learning.feedback as F

    monkeypatch.setattr(F, "FEEDBACK_DIR", tmp_path)
    monkeypatch.setattr(F, "ADMISSIONS_PATH", tmp_path / "adm.jsonl")

    assert F.record_admissions([]) == 0
    n = F.record_admissions(
        [
            {"feedback_id": "a1", "stage": "admitted", "delta_ref": "d1"},
            {"feedback_id": "a1", "stage": "trained", "delta_ref": "d1"},
        ]
    )
    assert n == 2
    assert F.admission_status("a1") == "trained"
    assert F.admission_status("missing") is None


# ---------------------------------------------------------------------------
# R2: promotion evidence binding
# ---------------------------------------------------------------------------
def _r2_state(tmp_path, monkeypatch, compare: dict, version: str = "9.9.9"):
    import json

    import factory.learning.policy as policy

    st = tmp_path / "state"
    st.mkdir(exist_ok=True)
    (st / f"gate_{version.replace('.', '_')}.json").write_text(
        json.dumps({"ok": True, "version": version})
    )
    (st / "compare_to_production_latest.json").write_text(json.dumps(compare))
    monkeypatch.setattr(policy, "STATE_DIR", st)
    return policy


def test_r2_identity_date_eval_missing_policy_holds(monkeypatch, tmp_path):
    """R2 repro: {"ok":true,"candidate_bytes":2M,"checks":{}} must not promote."""
    from unittest.mock import patch

    policy = _r2_state(
        tmp_path,
        monkeypatch,
        {"ok": True, "candidate_bytes": 2_000_000, "checks": {}},
    )
    with patch(
        "factory.registry.get_version_entry", return_value={"status": "candidate"}
    ):
        p = policy.evaluate_promote_policy(
            "9.9.9", policy={"min_compare_probe_pass_rate": 1.0}
        )
    assert p["ok"] is False
    for reason in (
        "compare_candidate_version_missing",
        "compare_timestamp_missing",
        "compare_run_id_missing",
        "compare_candidate_digest_missing",
        "compare_neural_results_missing",
    ):
        assert reason in p["reasons"], p["reasons"]


def test_r2_fully_bound_report_promotes_and_tamper_holds(monkeypatch, tmp_path):
    import hashlib
    import json
    from unittest.mock import patch

    from factory.state import utc_now

    import factory.learning.policy as policy

    ckpt = tmp_path / "cand.pt"
    ckpt.write_bytes(b"x" * 2_000_000)
    digest = "sha256:" + hashlib.sha256(b"x" * 2_000_000).hexdigest()
    st = tmp_path / "state"
    st.mkdir(exist_ok=True)
    (st / "gate_1_2_3.json").write_text(json.dumps({"ok": True, "version": "1.2.3"}))
    lineage = {
        "run_id": "run-42",
        "candidate_version": "1.2.3",
        "base_sha256": "sha256:" + "b" * 64,
        "config_sha256": "c" * 64,
        "tokenizer_digest": "sha256:" + "d" * 64,
        "data_sha256": "e" * 64,
    }
    report = {
        "schema": policy.COMPARE_SCHEMA_VERSION,
        "ok": True,
        "candidate_version": "1.2.3",
        "candidate_sha256": digest,
        "candidate_bytes": 2_000_000,
        "run_id": "run-42",
        "created_at": utc_now(),
        "checks": {"neural": {"results": [{"ok": True}, {"ok": True}, {"ok": False}]}},
        "candidate_manifest": lineage,
        "base_sha256": lineage["base_sha256"],
        "config_sha256": lineage["config_sha256"],
        "tokenizer_digest": lineage["tokenizer_digest"],
        "data_sha256": lineage["data_sha256"],
    }
    (st / "compare_to_production_latest.json").write_text(json.dumps(report))
    monkeypatch.setattr(policy, "STATE_DIR", st)
    entry = {
        "status": "candidate",
        "stages": {"sft": {"checkpoint": str(ckpt)}},
        "lineage": lineage,
    }

    with patch("factory.registry.get_version_entry", return_value=entry):
        assert (
            policy.evaluate_promote_policy(
                "1.2.3", policy={"min_compare_probe_pass_rate": 0.5}
            )["ok"]
            is True
        )

    report["candidate_sha256"] = "sha256:" + "0" * 64
    (st / "compare_to_production_latest.json").write_text(json.dumps(report))
    with patch("factory.registry.get_version_entry", return_value=entry):
        p2 = policy.evaluate_promote_policy(
            "1.2.3", policy={"min_compare_probe_pass_rate": 0.5}
        )
    assert p2["ok"] is False
    assert "candidate_fingerprint_mismatch" in p2["reasons"]


def test_r2_stale_and_wrong_candidate_hold(monkeypatch, tmp_path):
    """F07: stale reports and reports for another version cannot promote."""
    import json
    from unittest.mock import patch

    from factory.state import utc_now

    import factory.learning.policy as policy

    st = tmp_path / "state"
    st.mkdir(exist_ok=True)
    (st / "gate_1_2_3.json").write_text(json.dumps({"ok": True, "version": "1.2.3"}))
    (st / "compare_to_production_latest.json").write_text(
        json.dumps(
            {
                "ok": True,
                "candidate_version": "9.9.9",
                "candidate_sha256": "sha256:" + "a" * 64,
                "candidate_bytes": 2_000_000,
                "run_id": "run-old",
                "created_at": "2020-01-01T00:00:00Z",
                "checks": {"neural": {"results": [{"ok": True}]}},
            }
        )
    )
    monkeypatch.setattr(policy, "STATE_DIR", st)
    entry = {"status": "candidate", "stages": {"sft": {}}}
    with patch(
        "factory.learning.policy._registered_candidate_digest",
        return_value=("sha256:" + "a" * 64, "registered"),
    ), patch("factory.registry.get_version_entry", return_value=entry):
        p = policy.evaluate_promote_policy("1.2.3")
    assert p["ok"] is False
    assert any(r.startswith("candidate_mismatch") for r in p["reasons"])
    assert any(r.startswith("stale_compare_report") for r in p["reasons"])


# ---------------------------------------------------------------------------
# F04 trust gap: verified reviewers + evidence shape
# ---------------------------------------------------------------------------

def test_f04_unverified_reviewer_quarantines(tmp_path, monkeypatch):
    import json
    from unittest.mock import patch

    import factory.learning.reviewers as reviewers_mod
    from factory.learning import delta

    p = tmp_path / "reviewers.json"
    p.write_text(
        json.dumps({"auth_mode": "registry_allowlist", "reviewers": {}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("KRUSHI_REVIEWERS", str(p))
    reviewers_mod.load_registry.cache_clear()
    try:
        fb = [
            {
                "id": "c1",
                "query": "Cotton irrigation question here?",
                "correction": "A reviewed correction long enough for gates.",
                "reviewer": "random-person",
                "evidence": "https://example.org/e",
                "consent_training": True,
            }
        ]
        with patch.object(delta, "list_feedback", return_value=fb):
            r = delta.build_sft_delta(
                min_rows=1,
                max_rows=10,
                include_gold_sample=0,
                mark_feedback_used=False,
                out_name="test_f04_q.jsonl",
                enforce_min_rows=False,
            )
    finally:
        reviewers_mod.load_registry.cache_clear()
    assert r["n_records"] == 0
    assert r["quarantined_count"] == 1
    assert r["quarantined_sample"][0]["reason"] == "reviewer_not_verified"


def test_f04_verified_reviewer_admits_with_lineage(tmp_path, monkeypatch):
    import json
    from unittest.mock import patch

    import factory.learning.reviewers as reviewers_mod
    from factory.learning import delta

    p = tmp_path / "reviewers.json"
    p.write_text(
        json.dumps(
            {
                "auth_mode": "registry_allowlist",
                "reviewers": {"agro-x": {"role": "agronomist"}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("KRUSHI_REVIEWERS", str(p))
    reviewers_mod.load_registry.cache_clear()
    try:
        fb = [
            {
                "id": "c2",
                "query": "Cotton irrigation question here?",
                "correction": "A reviewed correction long enough for gates here.",
                "reviewer": "agro-x",
                "evidence": "https://icar.gov.in/guide/x",
                "consent_training": True,
            }
        ]
        with patch.object(delta, "list_feedback", return_value=fb):
            r = delta.build_sft_delta(
                min_rows=1,
                max_rows=10,
                include_gold_sample=0,
                mark_feedback_used=False,
                out_name="test_f04_a.jsonl",
                enforce_min_rows=False,
            )
    finally:
        reviewers_mod.load_registry.cache_clear()
    assert r["n_records"] == 1
    rows = [
        json.loads(line)
        for line in open(r["absolute_path"], encoding="utf-8")
        if line.strip()
    ]
    lineage = rows[0]["lineage"]
    assert lineage["reviewer_role"] == "agronomist"
    assert lineage["evidence_status"] == "format_accepted_unverified"
    assert lineage["review_auth_mode"] == "registry_allowlist"


def test_f04_non_allowlisted_evidence_quarantines(tmp_path, monkeypatch):
    import json
    from unittest.mock import patch

    import factory.learning.reviewers as reviewers_mod
    from factory.learning import delta

    p = tmp_path / "reviewers.json"
    p.write_text(
        json.dumps(
            {
                "auth_mode": "registry_allowlist",
                "reviewers": {"agro-x": {"role": "agronomist"}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("KRUSHI_REVIEWERS", str(p))
    reviewers_mod.load_registry.cache_clear()
    try:
        fb = [
            {
                "id": "c3",
                "query": "Cotton irrigation question here?",
                "correction": "A reviewed correction long enough for gates here.",
                "reviewer": "agro-x",
                "evidence": "https://random-blog.example.net/post",
                "consent_training": True,
            }
        ]
        with patch.object(delta, "list_feedback", return_value=fb):
            r = delta.build_sft_delta(
                min_rows=1,
                max_rows=10,
                include_gold_sample=0,
                mark_feedback_used=False,
                out_name="test_f04_e.jsonl",
                enforce_min_rows=False,
            )
    finally:
        reviewers_mod.load_registry.cache_clear()
    assert r["n_records"] == 0
    assert r["quarantined_sample"][0]["reason"].startswith("evidence_rejected")


# ---------------------------------------------------------------------------
# F12: parked chat service must not restore rejected neural text
# ---------------------------------------------------------------------------

def test_f12_ungrounded_chemical_never_in_outputs():
    """F12: a mocked ungrounded chemical answer must appear in no output field."""
    from unittest.mock import MagicMock, patch

    from products.farmer.services import agri_chat_service as svc

    service = svc.AgriChatService.__new__(svc.AgriChatService)
    service.use_rag = True
    service.retriever = MagicMock()
    service.retriever.retrieve.return_value = {
        "citations": [],
        "grounding_passed": False,
        "grounding_reason": "no_docs",
        "kg_nodes_count": 0,
        "retrieved_documents": [
            {"content_mr": "neem oil only", "answer": "organic measures"}
        ],
    }
    service.generator = MagicMock()
    with (
        patch.object(
            svc,
            "decide_route",
            return_value=MagicMock(
                route="neural_agri", intent="agri", use_brand_router=False
            ),
        ),
        patch.object(
            svc,
            "apply_product_route",
            return_value={
                "answer": "Spray Coragen 10ml for best kill rate fixed.",
                "neural_used": True,
                "latency_ms": 5,
                "mode": "m",
                "product_route": {},
            },
        ),
    ):
        res = service.generate_response("pest control?")
    blob = (res["answer"] + res["neural_answer"] + res["formatted_response"]).lower()
    assert "coragen" not in blob
    assert res["neural_answer_rewritten"] is True
    assert res["grounding_reason"] == "ungrounded_chemical:coragen"


def test_f12_grounded_answer_passes_through():
    from unittest.mock import MagicMock, patch

    from products.farmer.services import agri_chat_service as svc

    service = svc.AgriChatService.__new__(svc.AgriChatService)
    service.use_rag = True
    service.retriever = MagicMock()
    service.retriever.retrieve.return_value = {
        "citations": [{"citation_idx": 1, "source": "icar"}],
        "grounding_passed": True,
        "grounding_reason": "lexical",
        "kg_nodes_count": 1,
        "retrieved_documents": [
            {"content_mr": "neem oil guidance", "answer": "organic measures"}
        ],
    }
    service.generator = MagicMock()
    with (
        patch.object(
            svc,
            "decide_route",
            return_value=MagicMock(
                route="neural_agri", intent="agri", use_brand_router=False
            ),
        ),
        patch.object(
            svc,
            "apply_product_route",
            return_value={
                "answer": "Use neem oil 5ml per liter for sucking pests control ok.",
                "neural_used": True,
                "latency_ms": 5,
                "mode": "m",
                "product_route": {},
            },
        ),
    ):
        res = service.generate_response("pest control?")
    assert "neem oil" in res["answer"].lower()
    assert res["neural_answer_rewritten"] is False
