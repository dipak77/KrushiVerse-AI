# Phase C Super Quality — Sign-off Checklist

## C0 Baseline
- [ ] Ran `python -m apps.qa_eval_app.app --suite all --engine raw_neural`
- [ ] Saved/copied `gap_fill_targets` → `phase_c/gap_fill_targets.json`
- [ ] Noted baseline pass % and avg KW %

## C1 Quarantine
- [ ] Weather invent rows rejected
- [ ] Cross-crop copy-paste shells rejected
- [ ] `quarantine_rejected.jsonl` written

## C2 Curated seed
- [ ] All bulk-30 have super answers (keyword ≥ 0.50)
- [ ] All P0 gap skills have ≥ 1 curated card
- [ ] `curated_seed.json` written

## C3–C6 Build
- [ ] Paraphrases ×3–5 per curated card
- [ ] Lake share ≤ 40% of final
- [ ] Mix agri 88–92% / brand 8–12%
- [ ] `sft_instruct_phase_c_super.jsonl` written

## C7 Report
- [ ] SQ pass_rate ≥ 0.90
- [ ] ≥ 20 crops
- [ ] P0 skills ≥ 5 rows each
- [ ] `phase_c_sq_report.json` written
- [ ] Holdouts frozen

## C8 Ready for Phase D
- [ ] `PHASE_C_LATEST.json` pointer
- [ ] Human review of 20 random agri rows (doses look sane)
- [ ] **Do not start long SFT until this line is signed**

**Signed:** _________________ **Date:** ________
