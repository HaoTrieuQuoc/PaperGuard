"""DIC loader + word-level matcher. DIC is used ONLY as candidate generator / soft feature /
canonicalizer (its own matching_policy: auto_label_as_gold = false)."""
import glob
import json
import os
import re

from .text_utils import nfkc, norm_key, DEFAULT_VALUE_PATTERNS, DEFAULT_CITATION_PATTERNS

LABEL_FILES = {"MODEL": "model.json", "DATASET": "dataset.json", "METRIC": "metric.json",
               "SPLIT": "split.json", "VALUE": "value.json", "CITATION": "citation.json"}
_EDGE = re.compile(r"^[\(\[\{\"'“‘,;:]+|[\)\]\}\"'”’,;:.]+$")


def norm_word(w):
    return _EDGE.sub("", nfkc(w))


def _toks(text):
    return tuple(t for t in (norm_word(x) for x in nfkc(text).split()) if t)


class Dictionary:
    def __init__(self, dic_dir=None):
        self.alias = {}        # (tokens) -> list of entries (case sensitive key)
        self.alias_lc = {}     # (lower tokens) -> list of entries (case insensitive aliases)
        self.max_len = 1
        self.canon_lc = {}     # (label, norm_key(alias)) -> canonical
        self.patterns = []     # (label, id, compiled)
        self.value_patterns = None
        self.citation_patterns = None
        self.not_entity = set()
        self.version = "none"
        self.n_entries = 0
        if dic_dir and os.path.isdir(dic_dir):
            self._load(dic_dir)

    # -------------------------------------------------------------- loading
    def _add_entry(self, label, e):
        canonical = e.get("canonical") or (e.get("aliases") or [{}])[0].get("text")
        for a in e.get("aliases", []) or []:
            txt = a.get("text")
            if not txt:
                continue
            toks = _toks(txt)
            if not toks:
                continue
            rec = (label, canonical, e.get("id", ""), bool(a.get("requires_context", False)))
            if a.get("case_sensitive", True):
                self.alias.setdefault(toks, []).append(rec)
            else:
                self.alias_lc.setdefault(tuple(t.lower() for t in toks), []).append(rec)
            self.max_len = max(self.max_len, len(toks))
            self.canon_lc.setdefault((label, norm_key(txt)), canonical)
        if canonical:
            self.canon_lc.setdefault((label, norm_key(canonical)), canonical)
        self.n_entries += 1

    def _load(self, d):
        for label, fn in LABEL_FILES.items():
            p = os.path.join(d, fn)
            if not os.path.exists(p):
                continue
            with open(p, encoding="utf-8") as f:
                js = json.load(f)
            self.version = js.get("dictionary_version", self.version)
            for e in js.get("entries", []) or []:
                self._add_entry(label, e)
            pats = []
            for pt in js.get("patterns", []) or []:
                if not pt.get("enabled_by_default", True) or not pt.get("regex"):
                    continue
                flags = re.IGNORECASE if "IGNORECASE" in (pt.get("flags") or []) else 0
                try:
                    rx = re.compile(pt["regex"], flags)
                except re.error:
                    continue
                pats.append((pt.get("id", label), pt["regex"], flags))
                if label not in ("VALUE", "CITATION"):
                    self.patterns.append((label, pt.get("id", label), rx))
            if label == "VALUE" and pats:
                self.value_patterns = [(i, r) for i, r, _ in pats]
            if label == "CITATION" and pats:
                # only numeric bracket markers are labeled by the teacher (author-year disabled)
                num = [(i, r) for i, r, _ in pats if "numeric" in i]
                self.citation_patterns = num or None
        sp = os.path.join(d, "dic_supplement.json")
        if os.path.exists(sp):
            with open(sp, encoding="utf-8") as f:
                js = json.load(f)
            for label in ("MODEL", "DATASET", "METRIC", "SPLIT"):
                for e in js.get(label, []) or []:
                    self._add_entry(label, e)
        rp = os.path.join(d, "rules.json")
        if os.path.exists(rp):
            with open(rp, encoding="utf-8") as f:
                js = json.load(f)
            for k in ("model_dataset", "metric"):
                node = js.get(k, {}) or {}
                for key in ("not_entity", "not_metric"):
                    for t in node.get(key, []) or []:
                        self.not_entity.add(norm_key(t))
            for t in (js.get("split", {}) or {}).get("not_split", []) or []:
                self.not_entity.add(norm_key(t))
        for p in glob.glob(os.path.join(d, "dic_gold*.json")):
            # optional gold dictionary (built from TRAIN papers only) – same entry format
            try:
                with open(p, encoding="utf-8") as f:
                    js = json.load(f)
                for label in ("MODEL", "DATASET", "METRIC", "SPLIT"):
                    for e in (js.get(label) or js.get("entries", {}).get(label, []) or []):
                        self._add_entry(label, e)
            except Exception:
                pass

    # -------------------------------------------------------------- queries
    def canonical(self, label, text):
        return self.canon_lc.get((label, norm_key(text)), None)

    def is_generic(self, text):
        return norm_key(text) in self.not_entity

    def match_words(self, words):
        """words: list of raw word strings (one line/block in reading order).
        Returns list of (i, j_exclusive, label, canonical, requires_context)."""
        nw = [norm_word(w) for w in words]
        lw = [w.lower() for w in nw]
        out = []
        n = len(words)
        for i in range(n):
            if not nw[i]:
                continue
            for L in range(min(self.max_len, n - i), 0, -1):
                key = tuple(nw[i:i + L])
                recs = self.alias.get(key) or self.alias_lc.get(tuple(lw[i:i + L]))
                if recs:
                    for (label, canon, _id, rc) in recs:
                        out.append((i, i + L, label, canon, rc))
                    break
        # regex patterns (metric @k, split folds ...) on the joined text
        if self.patterns:
            text, starts = "", []
            for w in words:
                starts.append(len(text))
                text += w + " "
            for label, pid, rx in self.patterns:
                for m in rx.finditer(text):
                    i = max(k for k in range(n) if starts[k] <= m.start())
                    j = max(k for k in range(n) if starts[k] < m.end()) + 1
                    out.append((i, j, label, m.group(0), True))
        return out

    def summary(self):
        return {"version": self.version, "entries": self.n_entries, "aliases": len(self.alias) + len(self.alias_lc),
                "patterns": len(self.patterns)}


def build_extractors(dic):
    from .text_utils import Extractors
    vp = dic.value_patterns if dic and dic.value_patterns else DEFAULT_VALUE_PATTERNS
    cp = dic.citation_patterns if dic and dic.citation_patterns else DEFAULT_CITATION_PATTERNS
    return Extractors(vp, cp)
