"""How well do the v2 and the v3 label files agree with the hand labels (text values of the hand-labelled papers)?

For v3 the hand labels are part of the build, so only the papers' OTHER text values (not hand-labelled) and the
automatic parts are informative; the main use is v2 vs hand: how wrong the old teacher was on text.
Usage: python compare_with_hand.py <labels/hand.jsonl> <v2_root> <v3_root>
"""
import collections
import json
import os
import sys

SLOTS = ["MODEL", "DATASET", "METRIC", "SPLIT"]


def load(root, pid, layout):
    if layout == "v2":
        ner = f"{root}/output_ner_repaired/output_ner/{pid}/ner/{pid}_ner.json"
        rel = f"{root}/re_output_RE_AUDITED/re_output/{pid}/re/{pid}_re.json"
        fac = f"{root}/fact_output (2)/fact_output/{pid}/fact/{pid}_fact.json"
    else:
        sub = "gold" if os.path.exists(f"{root}/gold/ner/{pid}") else "train"
        ner, rel, fac = (f"{root}/{sub}/{k}/{pid}/{pid}_{k}.json" for k in ("ner", "re", "fact"))
    n = json.load(open(ner, encoding="utf-8"))
    r = json.load(open(rel, encoding="utf-8")) if os.path.exists(rel) else {"relations": []}
    f = json.load(open(fac, encoding="utf-8")) if os.path.exists(fac) else {"facts": []}
    ents = {e["entity_id"]: e for e in n["entities"] if e.get("entity", True)}
    at = {}
    for e in ents.values():
        for o in e.get("word_orders") or []:
            at[(int(e["page"]), int(o))] = e
    heads = collections.defaultdict(dict)
    for x in r.get("relations", []):
        if x.get("re") is True and x.get("schema", "core") == "core":
            heads[x["tail"]["entity_id"]][x["head"]["type"]] = x["head"]["entity_id"]
    roles = {x["value_id"]: x.get("role") for x in f.get("facts", [])}
    return ents, at, heads, roles


def main():
    hand = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
    res = {}
    for name, root, layout in (("v2", sys.argv[2], "v2"), ("v3", sys.argv[3], "v3")):
        c = collections.Counter()
        cache = {}
        for h in hand:
            pid = h["paper_id"]
            if pid not in cache:
                try:
                    cache[pid] = load(root, pid, layout)
                except FileNotFoundError:
                    cache[pid] = None
            if cache[pid] is None:
                continue
            ents, at, heads, roles = cache[pid]
            keys = [tuple(k) for k in h["value"]["keys"]]
            e = at.get(keys[0])
            is_val = e is not None and e["entity_type"] == "VALUE"
            if h.get("not_value"):
                c["not_value_total"] += 1
                c["not_value_wrongly_VALUE"] += is_val
                continue
            c["value_total"] += 1
            c["value_found"] += is_val
            if not is_val:
                continue
            c["role_total"] += 1
            c["role_correct"] += roles.get(e["entity_id"]) == h["role"]
            for T in SLOTS:
                s = (h.get("slots") or {}).get(T)
                if s and s.get("unknown"):
                    continue
                got = heads.get(e["entity_id"], {}).get(T)
                if s:                                   # the sentence states it
                    c[f"{T}_gold_head"] += 1
                    want = {tuple(k) for k in s["keys"]}
                    ok = got is not None and {(int(ents[got]["page"]), int(o)) for o in ents[got]["word_orders"]} & want
                    c[f"{T}_head_correct"] += bool(ok)
                else:
                    c[f"{T}_gold_null"] += 1
                    c[f"{T}_null_correct"] += got is None
        res[name] = c

    def pct(c, a, b):
        return f"{100 * c[a] / c[b]:.1f}% ({c[a]}/{c[b]})" if c[b] else "-"

    rows = [("Số trong câu văn được gắn VALUE", "value_found", "value_total"),
            ("Không phải số liệu nhưng bị gắn VALUE", "not_value_wrongly_VALUE", "not_value_total"),
            ("Vai trò (role) đúng", "role_correct", "role_total")]
    for T in SLOTS:
        rows.append((f"{T}: gắn đúng khi câu có nêu", f"{T}_head_correct", f"{T}_gold_head"))
        rows.append((f"{T}: để trống đúng khi câu không nêu", f"{T}_null_correct", f"{T}_gold_null"))
    print(f"| Chỉ số (so với nhãn tay) | v2 | v3 |\n|---|---|---|")
    for label, a, b in rows:
        print(f"| {label} | {pct(res['v2'], a, b)} | {pct(res['v3'], a, b)} |")
    json.dump({k: dict(v) for k, v in res.items()}, open("compare_with_hand.json", "w"), indent=1)


if __name__ == "__main__":
    main()
