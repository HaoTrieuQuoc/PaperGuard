"""Print phase-1 decisions on val gold mentions that disagree with the gold cell (for error analysis)."""
import json, sys
import phase1_sim as S, phase1

prm = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {"lam": 1.0, "gap": 1.0, "theta": 2, "topk_ok": True}
od = phase1.OUT / "fused" / "val"
L, C, P, PR = S.load("val", "fused", od)
for c in C:
    p = P.get(c["pdf_id"])
    if p is None or not p.keys:
        continue
    lab = L[c["mid"]]
    gold = {tuple(x) for x in lab["cells"]}
    for mi, m in enumerate(p.d["mentions"]):
        co, oc = S.core_occ(m)
        if (m["sent"], co, oc) != (c["pdf_sentence"], c["value"], c["occurrence"]) or not S.eligible(m, "p1"):
            continue
        ag, ty = S.agree_mask(p, m["num"]), S.typo_mask(p, m["num"])
        d, i = S.decide_p1(p, m, m["num"], ag, ty, prm)
        if d == "-" or tuple(p.keys[i]) in gold:
            continue
        k = p.keys[i]
        cc = p.cells[k]
        print(f"[{d}] {c['value']} fact={lab['fact']} gold={sorted(gold)[:2]} n_agree={int(ag.sum())} rank={m['rank'][i]} "
              f"slot={m['slot'][i]:.1f}")
        print("   S:", m["text"][:200])
        print("   ->", cc["table_label"], "|", " › ".join(x for x in cc["row_path"] if x)[:60], "|",
              " › ".join(cc["col_path"])[:60], "=", cc["text"], "| note:", lab["note"][:80])
