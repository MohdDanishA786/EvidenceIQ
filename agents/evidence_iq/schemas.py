"""Source locations are one-based. IDs are content-derived."""
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Evidence:
    document_id: str
    evidence_id: str
    document_name: str
    file_type: str
    text: str
    page: int | None = None
    sheet: str | None = None
    row: int | None = None
    line: int | None = None
    context: str | None = None

    def to_dict(self):
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class Document:
    document_id: str
    name: str
    file_type: str
    evidence: list[Evidence]
    ocr_required: bool = False

    def metadata(self):
        return dict(document_id=self.document_id, name=self.name, file_type=self.file_type,
                    evidence_count=len(self.evidence), ocr_required=self.ocr_required)
