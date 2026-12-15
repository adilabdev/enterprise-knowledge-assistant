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
    department: str | None = None
    external_llm_ok: bool | None = None
    language: str | None = None
    
    
@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    text: str
    heading: str
    page: int | None
    file_type: str
    department: str
    external_llm_ok: bool
    language: str