"""Canonical records of the Consistency module (pg-consistency-2.0).

Typed records with explicit provenance, used next to the 1.0 dict claims (checker.py / consistency.json 1.0 are
unchanged). An "experiment record" is not a separate class: it is an `Observation` whose `context` is resolved.

Every context value is a `Field` with an explicit status:

  extracted       printed at the place the field describes (header, row label, sentence)  -> value + source
  inherited       taken from a wider scope (caption, parent header, legend, sibling)       -> value + source
  not_reported    the paper does not say it (e.g. no split given)                         -> no value
  not_applicable  the field has no meaning here (e.g. training config of a dataset row)   -> no value
  unresolved      evidence exists but is ambiguous or conflicting                          -> no value, candidates

A missing value is never filled in silently: a value always comes with the source that states it.

Verdicts (VerificationResult): SUPPORTED means the evidence is consistent with the claim, not that the scientific
result is independently proven true.
"""
from __future__ import annotations

import dataclasses
import json
import typing
from dataclasses import dataclass, field

SCHEMA_VERSION = "pg-consistency-2.0"

STATUSES = ("extracted", "inherited", "not_reported", "not_applicable", "unresolved")
WITH_VALUE = ("extracted", "inherited")

SOURCE_KINDS = ("header", "parent_header", "group_header", "row_label", "caption", "legend", "sibling_columns",
                "table_structure", "vocabulary", "sentence", "previous_sentence", "section", "table_cell", "manual")

COLUMN_ROLES = ("evaluation_dataset", "metric", "aggregate_metric", "training_configuration", "model", "condition",
                "unknown")
ROW_ROLES = ("training_configuration", "model", "experiment_condition", "baseline", "unknown")

CONTEXT_FIELDS = ("model", "model_variant", "training_configuration", "training_datasets", "evaluation_dataset",
                  "split", "metric", "aggregation", "condition")

CLAIM_TYPES = ("single_result", "performance_comparison", "performance_progression", "from_to_comparison",
               "numerical_range", "aggregate_result", "dataset_statistics", "other")
ALIGNMENT_TYPES = ("text_to_table", "text_to_text", "table_to_table")
VERDICTS = ("SUPPORTED", "CONTRADICTED", "NOT_COMPARABLE", "UNRESOLVED")
SEVERITIES = ("info", "warning", "error")


class SchemaError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


# ------------------------------------------------------------------------------------------------ records
@dataclass
class Source:
    """Where a value is stated. `ref` is the id of the record (table/column/row/cell/sentence id)."""
    kind: str
    ref: str = ""
    text: str = ""
    page: int | None = None
    bbox: list | None = None

    def validate(self, path: str = "source") -> list[str]:
        return [] if self.kind in SOURCE_KINDS else [f"{path}.kind: unknown source kind {self.kind!r}"]


@dataclass
class Field:
    value: typing.Any = None
    status: str = "unresolved"
    source: Source | None = None
    method: str = ""                       # rule / model that set the value ("caption_legend", "vocab_dataset", ...)
    confidence: float = 0.0
    explanation: str = ""
    candidates: list = field(default_factory=list)   # for unresolved: the competing values

    @classmethod
    def of(cls, value, kind: str, ref: str = "", text: str = "", *, inherited: bool = False, method: str = "",
           confidence: float = 1.0, explanation: str = "", page=None, bbox=None) -> "Field":
        return cls(value, "inherited" if inherited else "extracted", Source(kind, ref, text, page, bbox), method,
                   confidence, explanation)

    @classmethod
    def missing(cls, status: str = "not_reported", explanation: str = "", candidates: list | None = None) -> "Field":
        return cls(None, status, None, "", 0.0, explanation, list(candidates or []))

    @property
    def known(self) -> bool:
        return self.status in WITH_VALUE

    def validate(self, path: str = "field") -> list[str]:
        err = []
        if self.status not in STATUSES:
            err.append(f"{path}.status: {self.status!r} not in {STATUSES}")
        elif self.status in WITH_VALUE:
            if self.value in (None, "", []):
                err.append(f"{path}: status {self.status} needs a value")
            if self.source is None:
                err.append(f"{path}: status {self.status} needs a source")
        elif self.value not in (None, "", []):
            err.append(f"{path}: status {self.status} must not carry a value (got {self.value!r})")
        if self.source is not None:
            err += self.source.validate(path + ".source")
        if not 0.0 <= float(self.confidence) <= 1.0:
            err.append(f"{path}.confidence out of [0, 1]")
        return err


@dataclass
class ColumnInfo:
    column_id: str
    col: int
    original_header: str
    header_path: list = field(default_factory=list)      # top -> bottom (group headers first)
    role: str = "unknown"
    dataset: Field = field(default_factory=Field)
    metric: Field = field(default_factory=Field)
    aggregation: Field = field(default_factory=Field)    # "mean over datasets" for an aggregate column
    unit: Field = field(default_factory=Field)
    aliases: list = field(default_factory=list)          # other spellings stated by the paper ("UCert" = "certified ...")
    confidence: float = 0.0
    explanation: str = ""
    flags: list = field(default_factory=list)            # review flags: low_confidence, multi_level, ...

    def validate(self, path: str = "column") -> list[str]:
        err = [] if self.role in COLUMN_ROLES else [f"{path}.role: {self.role!r} not in {COLUMN_ROLES}"]
        for n in ("dataset", "metric", "aggregation", "unit"):
            err += getattr(self, n).validate(f"{path}.{n}")
        if self.role == "aggregate_metric" and not self.metric.known and self.metric.status != "unresolved":
            err.append(f"{path}: aggregate_metric column without metric status")
        return err


@dataclass
class RowInfo:
    row_id: str
    row: int
    label: str
    role: str = "unknown"
    model: Field = field(default_factory=Field)
    model_variant: Field = field(default_factory=Field)
    training_configuration: Field = field(default_factory=Field)
    training_datasets: Field = field(default_factory=Field)
    evaluation_dataset: Field = field(default_factory=Field)   # from a row-group label ("SVHN" section)
    condition: Field = field(default_factory=Field)            # other row-group labels ("1-shot", "Closed")
    confidence: float = 0.0
    explanation: str = ""
    flags: list = field(default_factory=list)

    def validate(self, path: str = "row") -> list[str]:
        err = [] if self.role in ROW_ROLES else [f"{path}.role: {self.role!r} not in {ROW_ROLES}"]
        for n in ("model", "model_variant", "training_configuration", "training_datasets", "evaluation_dataset",
                  "condition"):
            err += getattr(self, n).validate(f"{path}.{n}")
        if self.role == "training_configuration" and self.model.known and self.model.source \
                and self.model.source.kind == "row_label":
            err.append(f"{path}: a training configuration row cannot take its model from its own label")
        return err


@dataclass
class CellRecord:
    cell_id: str
    row_id: str
    column_id: str
    text: str
    value: float | None = None              # as printed, parsed
    normalized_value: float | None = None   # on a common scale (fraction x100 -> percent), None when not normalised
    unit: str = ""
    page: int | None = None
    bbox: list | None = None


@dataclass
class TableRecord:
    table_id: str
    document_id: str
    page: int
    label: str
    caption: str
    columns: list = field(default_factory=list)    # [ColumnInfo]
    rows: list = field(default_factory=list)       # [RowInfo]
    cells: list = field(default_factory=list)      # [CellRecord]
    footnotes: list = field(default_factory=list)  # caption sentences that define symbols / abbreviations
    header_rows: int = 0
    provenance: dict = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def column(self, column_id: str) -> ColumnInfo | None:
        return next((c for c in self.columns if c.column_id == column_id), None)

    def row(self, row_id: str) -> RowInfo | None:
        return next((r for r in self.rows if r.row_id == row_id), None)

    def validate(self, path: str = "table") -> list[str]:
        err = []
        cid, rid = {c.column_id for c in self.columns}, {r.row_id for r in self.rows}
        for k, c in enumerate(self.columns):
            err += c.validate(f"{path}.columns[{k}]")
        for k, r in enumerate(self.rows):
            err += r.validate(f"{path}.rows[{k}]")
        for k, c in enumerate(self.cells):
            if c.column_id not in cid:
                err.append(f"{path}.cells[{k}]: column {c.column_id!r} not in table")
            if c.row_id not in rid:
                err.append(f"{path}.cells[{k}]: row {c.row_id!r} not in table")
        return err

    def observations(self) -> list["Observation"]:
        """One observation per numeric cell, its context resolved from its row and column (the experiment record)."""
        cols = {c.column_id: c for c in self.columns}
        rows = {r.row_id: r for r in self.rows}
        out = []
        for cell in self.cells:
            col, row = cols[cell.column_id], rows[cell.row_id]
            ctx = {
                "model": row.model, "model_variant": row.model_variant,
                "training_configuration": row.training_configuration, "training_datasets": row.training_datasets,
                "evaluation_dataset": col.dataset if col.dataset.known or not row.evaluation_dataset.known
                else row.evaluation_dataset,
                "metric": col.metric, "aggregation": col.aggregation,
                "split": Field.missing("not_reported"),
                "condition": row.condition if row.condition.status != "unresolved" else Field.missing("not_reported"),
            }
            out.append(Observation(
                observation_id=f"{self.document_id}:{cell.cell_id}", value=cell.value,
                normalized_value=cell.normalized_value, unit=cell.unit, text=cell.text, context=ctx,
                provenance={"document_id": self.document_id, "table_id": self.table_id, "row_id": row.row_id,
                            "column_id": col.column_id, "cell_id": cell.cell_id, "page": cell.page, "bbox": cell.bbox},
                mapping_source="table_structure"))
        return out


@dataclass
class Observation:
    observation_id: str
    value: float | None
    normalized_value: float | None = None
    unit: str = ""
    text: str = ""
    context: dict = field(default_factory=dict)          # CONTEXT_FIELDS -> Field
    provenance: dict = field(default_factory=dict)       # document/table/row/column/cell or sentence ids, page, bbox, span
    mapping_source: str = ""                             # how the value was tied to its context

    def validate(self, path: str = "observation") -> list[str]:
        err = []
        for k, f in self.context.items():
            if k not in CONTEXT_FIELDS:
                err.append(f"{path}.context: unknown field {k!r}")
            err += f.validate(f"{path}.context.{k}")
        if not self.provenance:
            err.append(f"{path}: no provenance")
        return err


@dataclass
class ClaimFrame:
    claim_id: str
    document_id: str
    sentence_id: str
    section_id: str = ""
    claim_type: str = "other"
    text: str = ""
    context: dict = field(default_factory=dict)          # shared by every observation unless it overrides
    observations: list = field(default_factory=list)     # [Observation]
    comparison: dict = field(default_factory=dict)       # {"pattern": "from_to", "order": [...], ...}
    evidence_spans: list = field(default_factory=list)   # [[start, end]] in `text`

    def validate(self, path: str = "claim") -> list[str]:
        err = [] if self.claim_type in CLAIM_TYPES else [f"{path}.claim_type: {self.claim_type!r} not in {CLAIM_TYPES}"]
        for k, f in self.context.items():
            if k not in CONTEXT_FIELDS:
                err.append(f"{path}.context: unknown field {k!r}")
            err += f.validate(f"{path}.context.{k}")
        for k, o in enumerate(self.observations):
            err += o.validate(f"{path}.observations[{k}]")
        return err


@dataclass
class Alignment:
    alignment_id: str
    source_observation_id: str
    target_evidence_id: str
    alignment_type: str
    matching_method: str
    matched_context_fields: list = field(default_factory=list)
    conflicting_context_fields: list = field(default_factory=list)
    unresolved_context_fields: list = field(default_factory=list)
    confidence: float = 0.0
    provenance: dict = field(default_factory=dict)

    def validate(self, path: str = "alignment") -> list[str]:
        err = [] if self.alignment_type in ALIGNMENT_TYPES else [f"{path}.alignment_type: {self.alignment_type!r}"]
        for n in ("matched_context_fields", "conflicting_context_fields", "unresolved_context_fields"):
            err += [f"{path}.{n}: unknown field {k!r}" for k in getattr(self, n) if k not in CONTEXT_FIELDS]
        if set(self.matched_context_fields) & set(self.conflicting_context_fields):
            err.append(f"{path}: a field cannot both match and conflict")
        if not 0.0 <= float(self.confidence) <= 1.0:
            err.append(f"{path}.confidence out of [0, 1]")
        return err


@dataclass
class Verdict:
    verdict_id: str
    verdict: str
    comparison_type: str
    compared_values: list = field(default_factory=list)
    comparison_rule: str = ""
    context_compatibility: str = ""        # "compatible" / "different:<fields>" / "unknown:<fields>"
    evidence_references: list = field(default_factory=list)
    explanation: str = ""
    confidence: float = 0.0
    severity: str = "info"
    alignment_id: str = ""

    def validate(self, path: str = "verdict") -> list[str]:
        err = []
        if self.verdict not in VERDICTS:
            err.append(f"{path}.verdict: {self.verdict!r} not in {VERDICTS}")
        if self.comparison_type not in ALIGNMENT_TYPES:
            err.append(f"{path}.comparison_type: {self.comparison_type!r}")
        if self.severity not in SEVERITIES:
            err.append(f"{path}.severity: {self.severity!r}")
        if self.verdict == "CONTRADICTED" and not self.context_compatibility.startswith("compatible"):
            err.append(f"{path}: CONTRADICTED needs compatible contexts (got {self.context_compatibility!r})")
        if not self.evidence_references:
            err.append(f"{path}: no evidence references")
        return err


# ------------------------------------------------------------------------------------------- (de)serialise
RECORDS = {c.__name__: c for c in (Source, Field, ColumnInfo, RowInfo, CellRecord, TableRecord, Observation, ClaimFrame,
                                   Alignment, Verdict)}
# list / dict members holding records
_NESTED = {("TableRecord", "columns"): ColumnInfo, ("TableRecord", "rows"): RowInfo,
           ("TableRecord", "cells"): CellRecord, ("ClaimFrame", "observations"): Observation,
           ("ClaimFrame", "context"): Field, ("Observation", "context"): Field}


def to_dict(rec) -> dict:
    """Plain JSON-able dict; the record type is kept in "_type"."""
    if dataclasses.is_dataclass(rec):
        out = {"_type": type(rec).__name__}
        for f in dataclasses.fields(rec):
            out[f.name] = to_dict(getattr(rec, f.name))
        return out
    if isinstance(rec, dict):
        return {k: to_dict(v) for k, v in rec.items()}
    if isinstance(rec, (list, tuple)):
        return [to_dict(v) for v in rec]
    return rec


def from_dict(d, cls=None):
    if isinstance(d, list):
        return [from_dict(x, cls) for x in d]
    if not isinstance(d, dict):
        return d
    name = d.get("_type") or (cls.__name__ if cls else None)
    if name not in RECORDS:
        return {k: from_dict(v) for k, v in d.items()}
    cls = RECORDS[name]
    hints = typing.get_type_hints(cls)
    kw = {}
    for f in dataclasses.fields(cls):
        if f.name not in d:
            continue
        v = d[f.name]
        nested = _NESTED.get((name, f.name))
        if nested and isinstance(v, dict):
            kw[f.name] = {k: from_dict(x, nested) for k, x in v.items()}
        elif nested and isinstance(v, list):
            kw[f.name] = [from_dict(x, nested) for x in v]
        elif hints.get(f.name) in (Field, Source, Field | None, Source | None) and isinstance(v, dict):
            kw[f.name] = from_dict(v, Field if "status" in v else Source)
        else:
            kw[f.name] = from_dict(v)
    return cls(**kw)


def dumps(rec) -> str:
    return json.dumps(to_dict(rec), ensure_ascii=False)


def loads(text: str):
    return from_dict(json.loads(text))


def check(rec) -> None:
    """Raise SchemaError when the record does not validate."""
    err = rec.validate()
    if err:
        raise SchemaError(err)
