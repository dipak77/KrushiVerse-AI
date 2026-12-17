"""Working Memory & Conversational Context Store.

Tracks user farm profile (location, acreage, crop history) across multi-turn sessions
for hyper-personalized Meta AI / Gemini / ChatGPT level responses.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT

MEMORY_PERSIST_PATH = REPO_ROOT / "data" / "lake" / "memory" / "sessions.json"


_DEV_NUM_TRANS = str.maketrans("०१२३४५६७८९", "0123456789")


@dataclass
class UserSessionMemory:
    session_id: str
    location: str | None = None
    acres: float | None = None
    primary_crops: list[str] = field(default_factory=list)
    last_query: str | None = None
    last_answer: str | None = None
    last_vision_diagnosis: str | None = None
    query_history: list[dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


class WorkingMemoryStore:
    """Persistent + in-memory session context store for personalized multi-turn advisory."""

    def __init__(self, max_history_per_session: int = 12, persist_path: Path | None = MEMORY_PERSIST_PATH):
        self._sessions: dict[str, UserSessionMemory] = {}
        self.max_history = max_history_per_session
        self.persist_path = persist_path
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        if not self.persist_path or not self.persist_path.exists():
            return
        try:
            raw = json.loads(self.persist_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for sid, item in raw.items():
                    if isinstance(item, dict):
                        self._sessions[sid] = UserSessionMemory(
                            session_id=str(item.get("session_id") or sid),
                            location=item.get("location"),
                            acres=item.get("acres"),
                            primary_crops=list(item.get("primary_crops") or []),
                            last_query=item.get("last_query"),
                            last_answer=item.get("last_answer"),
                            last_vision_diagnosis=item.get("last_vision_diagnosis"),
                            query_history=list(item.get("query_history") or [])[-self.max_history :],
                            created_at=float(item.get("created_at") or time.time()),
                            updated_at=float(item.get("updated_at") or time.time()),
                        )
        except Exception:
            pass

    def _save_to_disk(self) -> None:
        if not self.persist_path:
            return
        try:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {sid: asdict(mem) for sid, mem in list(self._sessions.items())[-100:]}
            tmp = self.persist_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.persist_path)
        except Exception:
            pass

    def get_or_create_session(self, session_id: str = "default_user") -> UserSessionMemory:
        if session_id not in self._sessions:
            self._sessions[session_id] = UserSessionMemory(session_id=session_id)
        return self._sessions[session_id]

    @staticmethod
    def _extract_implicit_profile(query: str) -> tuple[str | None, float | None, list[str]]:
        q = (query or "").translate(_DEV_NUM_TRANS)
        loc = None
        for c in (
            "Pune", "Nashik", "Nagpur", "Solapur", "Kolhapur", "Satara", "Sangli",
            "Jalgaon", "Ahmednagar", "Aurangabad", "Amravati", "Yavatmal", "Latur",
            "Akola", "Beed", "Parbhani", "Nanded", "Lasalgaon", "Baramati",
            "पुणे", "नाशिक", "नागपूर", "नागपुर", "सोलापूर", "सोलापुर", "सांगली",
            "सातारा", "कोल्हापूर", "लातूर", "अमरावती", "जालना", "जळगाव",
            "अहमदनगर", "अकोला", "बीड", "परभणी", "नांदेड", "लासलगाव", "बारामती",
        ):
            if re.search(rf"\b{re.escape(c)}\b", q, re.I) or c in q:
                loc = c
                break
        acres = None
        am = re.search(r"(\d+(?:\.\d+)?)\s*(?:एकर|acre|एकड़)", q, re.I)
        if am:
            try:
                acres = float(am.group(1))
            except Exception:
                acres = None
        else:
            hm = re.search(r"(\d+(?:\.\d+)?)\s*(?:हेक्टर|हेक्टेयर|hectare|ha)\b", q, re.I)
            if hm:
                try:
                    acres = round(float(hm.group(1)) * 2.47, 2)
                except Exception:
                    acres = None
        crops: list[str] = []
        try:
            from core.taxonomy.aliases import resolve_crops_smart

            crops = resolve_crops_smart(q)
        except Exception:
            crops = []
        return loc, acres, crops

    def update_vision_diagnosis(self, session_id: str, summary: str) -> UserSessionMemory:
        mem = self.get_or_create_session(session_id)
        mem.last_vision_diagnosis = (summary or "").strip()[:300] or None
        mem.updated_at = time.time()
        self._save_to_disk()
        return mem

    def update_session(
        self,
        session_id: str,
        *,
        query: str,
        crop: str | None = None,
        location: str | None = None,
        acres: float | None = None,
        response_summary: str | None = None,
    ) -> UserSessionMemory:
        mem = self.get_or_create_session(session_id)
        mem.last_query = query
        if response_summary:
            mem.last_answer = response_summary[:400]
        mem.updated_at = time.time()

        imp_loc, imp_ac, imp_crops = self._extract_implicit_profile(query)
        if location or imp_loc:
            mem.location = location or imp_loc
        if (acres and acres > 0) or (imp_ac and imp_ac > 0):
            mem.acres = acres or imp_ac
        for cp in ([crop] if crop else []) + imp_crops:
            if cp and cp not in mem.primary_crops:
                mem.primary_crops.append(cp)
        if len(mem.primary_crops) > 6:
            mem.primary_crops = mem.primary_crops[-6:]

        mem.query_history.append({
            "timestamp": mem.updated_at,
            "query": query,
            "crop": crop or (imp_crops[0] if imp_crops else None),
            "location": mem.location,
            "acres": mem.acres,
            "summary": (response_summary or "")[:240] or None,
        })

        if len(mem.query_history) > self.max_history:
            mem.query_history = mem.query_history[-self.max_history:]

        self._save_to_disk()
        return mem

    def build_memory_context_prompt(self, session_id: str = "default_user") -> str:
        mem = self.get_or_create_session(session_id)
        facts = []
        if mem.location:
            facts.append(f"Location: {mem.location}")
        if mem.acres:
            facts.append(f"Land Size: {mem.acres} acre(s)")
        if mem.primary_crops:
            facts.append(f"Primary Crops: {', '.join(mem.primary_crops)}")
        if mem.last_vision_diagnosis:
            facts.append(f"Recent Leaf Diagnosis: {mem.last_vision_diagnosis}")

        if not facts:
            return ""

        return "User Farm Profile — " + " | ".join(facts)


user_memory_store = WorkingMemoryStore()
