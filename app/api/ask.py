from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.generation.llm import LLMUnavailable

router = APIRouter()


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    # GÜVENSİZ: departman istemciden geliyor. Phase 9'da kimlik doğrulamadan alınacak.
    department: str


class CitationOut(BaseModel):
    number: int
    doc_id: str
    heading: str
    page: int | None


class AskResponse(BaseModel):
    text: str
    refused: bool
    reason: str
    citations: list[CitationOut]
    top_score: float | None


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request):
    service = getattr(request.app.state, "service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="Servis hazır değil")
    try:
        answer = service.ask(body.question, body.department)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except LLMUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error))
    return AskResponse(
        text=answer.text,
        refused=answer.refused,
        reason=answer.reason,
        citations=[CitationOut(number=c.number, doc_id=c.doc_id, heading=c.heading, page=c.page)
                   for c in answer.citations],
        top_score=answer.top_score,
    )