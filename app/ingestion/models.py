from dataclasses import dataclass, field


@dataclass
class Section:
    heading: str
    text: str
    page: int | None = None


@dataclass
class ParsedDocument:
    doc_id: str
    file_type: str
    sections: list[Section] = field(default_factory=list)