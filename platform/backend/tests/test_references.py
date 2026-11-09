"""Check References: parser, citations, matcher and the online flow with a fake source (no network)."""
from pathlib import Path

import pytest

from paperguard.references import ligatures
from paperguard.references.checker import verify_online
from paperguard.references.citations import _expand, link_citations
from paperguard.references.matcher import compare, verdict
from paperguard.references.parser import parse_entry, surname
from paperguard.references.sources import SourceError

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------- parser
@pytest.mark.parametrize("raw, style, title, year, first", [
    ("1. Breunig, M.M., Kriegel, H.P., Ng, R.T., Sander, J.: Lof: identifying density-based local outliers. "
     "In: Proceedings of the 2000 ACM SIGMOD. pp. 93�104 (2000)", "lncs", "Lof: identifying density-based local outliers", 2000, "breunig"),
    ('[3] M. Breunig, H.-P. Kriegel, and R. Ng, "LOF: identifying density-based local outliers," in Proc. SIGMOD, 2000, pp. 93-104.',
     "ieee", "LOF: identifying density-based local outliers", 2000, "breunig"),
    ("Kipf, T. N., & Welling, M. (2017). Semi-supervised classification with graph convolutional networks. In ICLR.",
     "apa", "Semi-supervised classification with graph convolutional networks", 2017, "kipf"),
    ("7. Kipf, T. N., & Welling, M. Semi-supervised classification with graph convolutional networks. arXiv preprint arXiv:1609.02907 , 2016.",
     "plain", "Semi-supervised classification with graph convolutional networks", 2016, "kipf"),
])
def test_parse_styles(raw, style, title, year, first):
    p = parse_entry(raw)
    assert p["style"] == style and p["title"] == title and p["year"] == year
    assert p["surnames"][0] == first


def test_parse_ids_pages_and_accents():
    p = parse_entry("2. Müller, E., Sánchez, P.I.: Ranking outlier nodes. In: ICDE. pp. 93�104 (2012). "
                    "https://doi.org/10.1109/ICDE.2012.111")
    assert p["doi"] == "10.1109/icde.2012.111" and p["pages"] == "93–104"
    assert p["surnames"] == ["muller", "sanchez"]
    assert parse_entry("Xu, K.: How powerful are GNNs? arXiv preprint arXiv:1810.00826 (2018)")["arxiv"] == "1810.00826"
    assert surname("Kendall, Alex") == "kendall" and surname("H.-P. Kriegel") == "kriegel"


def test_parse_ieee_year_not_from_pages_and_nested_quotes():
    p = parse_entry("[25] Z. Wu, S. Pan, and C. Zhang, “Graph wavenet for deep spatial-temporal graph modeling,” "
                    "in Proc. IJCAI, 2019, pp. 1907–1913.")
    assert p["year"] == 2019 and p["pages"] == "1907–1913"
    q = parse_entry("[29] W. Su and W. Fu, ““japan live dashboard” for covid-19: A scalable solution,” in MedInfo, 2021.")
    assert q["title"].endswith("A scalable solution") and q["year"] == 2021


def test_ligature_repair():
    tok = ROOT.parents[1] / "research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final/tokenizer.json"
    if not tok.exists():
        pytest.skip("LayoutNet tokenizer not available")
    ligatures.load_vocabulary(str(tok))
    assert ligatures.repair("learning with di erentiable pooling") == "learning with differentiable pooling"
    assert ligatures.repair("models of tra c ow") == "models of traffic flow"
    assert ligatures.repair("Partial dierential equation") == "Partial differential equation"
    assert ligatures.repair("Deep anomaly detection on attributed networks") == "Deep anomaly detection on attributed networks"


# ---------------------------------------------------------------------------- citations
def test_citation_ranges_and_links():
    assert _expand("3–5, 9") == [3, 4, 5, 9] and _expand("1,2") == [1, 2]
    entries = [{"number": n} for n in (1, 2, 3)]
    cites = [{"targets": [1, 4], "label": "[1, 4]", "page": 2, "bbox": [0, 0, 1, 1], "text": "see [1, 4]"},
             {"targets": [2], "label": "[2]", "page": 3, "bbox": [0, 0, 1, 1], "text": "as in [2]"}]
    link = link_citations(cites, entries)
    assert link["uncited"] == [3]
    assert link["unresolved"][0]["missing"] == [4]
    assert len(link["cited_at"][1]) == 1


# ---------------------------------------------------------------------------- matcher
REF = {"title": "Inductive representation learning on large graphs", "authors": ["W. Hamilton", "Z. Ying", "J. Leskovec"],
       "surnames": ["hamilton", "ying", "leskovec"], "year": 2017, "doi": None, "confidence": 0.9, "venue": "NeurIPS"}


def rec(**kw):
    base = {"title": "Inductive Representation Learning on Large Graphs", "authors": ["William L. Hamilton", "Rex Ying", "Jure Leskovec"],
            "year": 2017, "venue": "NeurIPS", "doi": "10.5555/3294771.3294869", "is_preprint": False}
    return {**base, **kw}


def test_verdict_statuses():
    assert verdict(REF, rec(), compare(REF, rec()))[0] == "VERIFIED"
    wrong_year = rec(year=2012)
    assert verdict(REF, wrong_year, compare(REF, wrong_year))[0] == "PARTIAL"
    fake = rec(authors=["Alice Nguyen", "Bob Tran"])          # real title, invented authors
    assert verdict(REF, fake, compare(REF, fake))[0] == "MISMATCH"
    other = rec(title="Graph attention networks", authors=["Petar Velickovic"])
    assert verdict(REF, other, compare(REF, other))[0] == "NOT_FOUND"
    reversed_names = rec(authors=["Hamilton William", "Ying, Rex", "Leskovec Jure"])
    assert verdict(REF, reversed_names, compare(REF, reversed_names))[0] == "VERIFIED"
    preprint = rec(year=2016, is_preprint=True)               # cited the 2017 published version, found the preprint
    assert verdict(REF, preprint, compare(REF, preprint))[0] == "VERIFIED"
    journal = rec(year=2020)                                  # online-first 2017, print issue 2020: same work
    assert verdict(REF, journal, compare(REF, journal))[0] == "VERIFIED"
    # a longer title that merely contains the cited one, by a co-author with the same surname: another paper
    longer = rec(title="A Cross-Attention Based Inductive Representation Learning on Large Graphs for Air Traffic",
                 authors=["Di Zuo", "Meng Hamilton"], year=2025)
    assert verdict(REF, longer, compare(REF, longer))[0] == "NOT_FOUND"


def test_false_positives_found_on_ten_new_papers():
    # a DOI whose hyphen was eaten when wrapped lines were joined is still the same DOI
    from paperguard.references.matcher import doi_key
    assert doi_key("10.1007/978-3-319-088679_49") == doi_key("10.1007/978-3-319-08867-9_49")
    assert parse_entry("1. A, B.: T. J. 11 (2010). https://doi.org/10.5555/1756006.1859912https://dl.acm.org/x")["doi"] \
        == "10.5555/1756006.1859912"
    # a short title by other authors is a namesake, not a fabricated reference
    book = {"title": "Cognitive psychology", "surnames": ["neisser", "smith"], "authors": ["U. Neisser", "J. Smith"],
            "year": 1967, "confidence": 0.9}
    other = rec(title="Cognitive Psychology", authors=["Robert Solso"], year=2008)
    assert verdict(book, other, compare(book, other))[0] == "NOT_FOUND"
    # a short record title only matches when it is the cited title minus its subtitle
    al = {"title": "Active learning for convolutional neural networks: A coreset approach", "surnames": ["sener"],
          "authors": ["O. Sener"], "year": 2018, "confidence": 0.9}
    cnn = rec(title="Convolutional Neural Networks", authors=["O. Sener"], year=2018)
    assert verdict(al, cnn, compare(al, cnn))[0] == "NOT_FOUND"


def test_web_resources_are_recognised():
    from paperguard.references.checker import is_web_resource
    for raw in ["9. Lora model, https : / / civitai . com / models / 25694 ? modelVersionId=143906",
                "28. von Platen, P., et al.: Diffusers: State-of-the-art diffusion models. https:// github.com/huggingface/diffusers (2022)",
                "25. Janosi, A., Steinbrunn, W.: Heart Disease. UCI Machine Learning Repository (1988). https://doi.org/10.24432/C52P4X"]:
        assert is_web_resource(raw, parse_entry(raw)), raw
    paper = "3. Ding, K., Li, J.: Deep anomaly detection on attributed networks. In: SDM. pp. 594-602 (2019)"
    assert not is_web_resource(paper, parse_entry(paper))


def test_citation_with_control_char_dash():
    class B:   # minimal PaperIR block
        label, page, order, id = "body_text", 3, 1, "p3-b1"
        lines = [{"text": "as in [9,10] and [11\x1514], see [15�18]", "bbox": [0, 0, 1, 1]}]
    from paperguard.references.citations import find_citations
    cites = find_citations([B()], [], numeric=True)
    assert [c["targets"] for c in cites] == [[9, 10], [11, 12, 13, 14], [15, 16, 17, 18]]


# ---------------------------------------------------------------------------- online flow (fake source)
class FakeClient:
    def __init__(self, records, quota_out=False):
        self.records, self.quota_out = records, quota_out
        self.calls, self.disabled = {"openalex": 0, "crossref": 0, "cache": 0}, {}

    def available(self, source):
        return source not in self.disabled

    def _hit(self, source, text):
        if self.quota_out:
            self.disabled[source] = f"{source}: quota"
            raise SourceError(self.disabled[source])
        self.calls[source] += 1
        return [r for r in self.records if r["title"].lower()[:20] in text.lower()]

    def openalex_by_dois(self, dois):
        return {}

    def crossref_doi(self, doi):
        return None

    def crossref_search(self, raw, n=3):
        return self._hit("crossref", raw)

    def openalex_title(self, title, n=5, exclude_preprints=False):
        return self._hit("openalex", title)

    def crossref_published(self, title, n=5):
        return []


def _report(raws):
    entries = []
    for i, raw in enumerate(raws, 1):
        p = parse_entry(raw)
        entries.append({"number": i, "text": raw, "parsed": {k: p[k] for k in ("authors", "title", "venue", "year", "pages",
                                                                                "doi", "arxiv", "url", "style", "confidence")},
                        "status": "PENDING", "flags": [], "match": None, "diffs": []})
    return {"entries": entries, "online": {"status": "pending", "done": 0, "total": len(entries)}}


RAWS = ["1. Hamilton, W., Ying, Z., Leskovec, J.: Inductive representation learning on large graphs. In: NeurIPS (2017)",
        "2. Nguyen, A., Tran, B.: A completely invented paper about quantum graph pooling. In: ICML (2021)"]


def test_online_flow_statuses_and_progress():
    seen = []
    rep = verify_online(_report(RAWS), FakeClient([{**rec(), "source": "Crossref", "surnames": ["hamilton", "ying", "leskovec"]}]),
                        workers=2, on_progress=lambda r: seen.append(r["online"]["done"]))
    by = {e["number"]: e["status"] for e in rep["entries"]}
    assert by == {1: "VERIFIED", 2: "NOT_FOUND"}
    assert rep["online"]["status"] == "done" and seen[-1] == 2
    assert rep["summary"]["by_status"]["VERIFIED"] == 1


def test_online_flow_when_sources_are_out_of_quota():
    rep = verify_online(_report(RAWS), FakeClient([], quota_out=True), workers=2)
    assert all(e["status"] == "ERROR" for e in rep["entries"])
    assert rep["online"]["status"] == "offline" and "quota" in rep["online"]["error"]


def test_doi_with_wrong_syntax_is_flagged_offline():
    from paperguard.references.checker import offline_check

    entries = [{"number": 1, "text": "1. Rowan, E.: Fact Matching. J. Sim. Inf. 5(1), 40-52 (2024). DOI: abc.123/not-a-doi.",
                "page": 3, "bbox": [0, 0, 1, 1]},
               {"number": 2, "text": "2. Vale, K.: Layout Pipelines. Proc. IDW 2, 11-19 (2023). doi:10.1007/978-3-031-1",
                "page": 3, "bbox": [0, 12, 1, 13]}]
    rep = offline_check({"references": {"entries": entries, "style": "n."}, "blocks": [], "metadata": {}, "front": {}})
    kinds = {e["number"]: [f["kind"] for f in e["flags"]] for e in rep["entries"]}
    assert "doi_format" in kinds[1] and "doi_format" not in kinds[2]
    # counted as a problem right away, before (or without) the online lookup
    assert rep["summary"]["counts"]["problem"] == 1 and rep["summary"]["counts"]["pending"] == 1


def test_reference_list_flags_from_the_camera_ready_review():
    from paperguard.references.checker import entry_flags, lost_capitals

    def kinds(text):
        return {f["kind"] for f in entry_flags(text, parse_entry(text))}

    assert "empty_pages" in kinds("29. Li, X.: Open-vocabulary detection. In: CVPR. pp. – (2024)")
    assert "empty_pages" not in kinds("29. Li, X.: Open-vocabulary detection. In: CVPR. pp. 16901–16911 (2024)")
    assert "lowercase_name" in kinds("4. Wang, A.: yolov8 for small objects. In: ICIP. pp. 1–5 (2024)")
    assert "lowercase_name" not in kinds("4. Mikolov, T.: Efficient word2vec training. In: ICLR. pp. 1–5 (2013)")
    assert lost_capitals("Sam 2: segment anything in images and videos", "SAM 2: Segment Anything in Images and Videos") == ["SAM"]
    assert lost_capitals("Deep residual learning", "Deep Residual Learning") == []


def test_outcome_buckets_add_up_and_uncited_is_apart():
    from paperguard.references.checker import summarize
    mk = lambda st, flags=(), cited=True: {"status": st, "flags": list(flags), "cited_at": [1] if cited else []}
    web = {"kind": "web_resource", "level": "info", "message": ""}
    dup = {"kind": "duplicate", "level": "warning", "message": ""}
    entries = [mk("VERIFIED"), mk("VERIFIED", cited=False), mk("VERIFIED", [dup]), mk("NOT_FOUND", [web]),
               mk("NOT_FOUND"), mk("PENDING")]
    c = summarize(entries)["counts"]
    assert c == {"ok": 2, "problem": 2, "web": 1, "pending": 1, "uncited": 1}
    assert c["ok"] + c["problem"] + c["web"] + c["pending"] == len(entries)
