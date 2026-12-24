import re
from dataclasses import dataclass, field

from app.generation.prompt import REFUSAL, build_messages

REFUSE_BELOW = 0.2
MAX_SOURCES = 3


@dataclass
class Citation:
    number: int
    chunk_id: str
    doc_id: str
    heading: str
    page: int | None


@dataclass
class Answer:
    text: str
    refused: bool
    reason: str
    citations: list = field(default_factory=list)
    top_score: float | None = None


def refusal(reason, top_score=None):
    return Answer(text=REFUSAL, refused=True, reason=reason, top_score=top_score)


def is_refusal(text):
    return REFUSAL.casefold() in " ".join(text.split()).casefold()


def parse_citations(text, sources):
    numbers = sorted({int(number) for number in re.findall(r"\[(\d+)\]", text)})
    citations = []
    for number in numbers:
        if 1 <= number <= len(sources):
            hit = sources[number - 1]
            citations.append(Citation(number, hit.chunk_id, hit.doc_id, hit.heading, hit.page))
    return citations


def answer_question(question, hits, llm, refuse_below=REFUSE_BELOW, max_sources=MAX_SOURCES):
    if not hits:
        return refusal("no_results")
    top_score = hits[0].score
    if top_score < refuse_below:
        return refusal("low_relevance", top_score)

    sources = [hit for hit in hits[:max_sources] if hit.score >= refuse_below]
    text = llm.chat(build_messages(question, sources))
    if is_refusal(text):
        return refusal("model_refused", top_score)

    citations = parse_citations(text, sources)
    if not citations:
        return refusal("no_valid_citation", top_score)
    return Answer(text=text, refused=False, reason="answered", citations=citations, top_score=top_score)