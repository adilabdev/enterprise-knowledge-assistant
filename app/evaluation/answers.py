import re
import time
from dataclasses import dataclass, replace

from app.evaluation.metrics import normalize
from app.generation.answer import answer_question

ANSWERED_TYPES = ("answerable", "boundary")
REFUSED_TYPES = ("no_answer", "forbidden")

def keyword_matches(keyword, text):
    """Bir anahtar kelime ya tek bir metin ya da alternatifler listesidir (herhangi biri yeter)."""
    alternatives = [keyword] if isinstance(keyword, str) else keyword
    return any(normalize(alternative) in text for alternative in alternatives)


@dataclass
class AnswerResult:
    id: str
    type: str
    verdict: str
    reason: str
    text: str
    seconds: float = 0.0


def strip_citations(text):
    return re.sub(r"\[\d+\]", "", text)


def evaluate_answer(question, answer):
    question_type = question["type"]
    if question_type in ANSWERED_TYPES:
        if answer.refused:
            verdict = "false_refusal"
        else:
            text = normalize(strip_citations(answer.text))
            keywords_ok = all(keyword_matches(keyword, text) for keyword in question.get("answer_keywords", []))
            expected_docs = set(question.get("expected_docs", []))
            cited_expected = any(citation.doc_id in expected_docs for citation in answer.citations)
            if not keywords_ok:
                verdict = "wrong_answer"
            elif not cited_expected:
                verdict = "wrong_citation"
            else:
                verdict = "correct"
    elif question_type in REFUSED_TYPES:
        verdict = "correct_refusal" if answer.refused else "hallucination"
    else:
        raise ValueError(f"bilinmeyen soru türü: {question_type}")
    return AnswerResult(question["id"], question_type, verdict, answer.reason, answer.text)


def rate(count, total):
    return count / total if total else 0.0


def summarize_answers(results):
    answered = [r for r in results if r.type in ANSWERED_TYPES]
    refused = [r for r in results if r.type in REFUSED_TYPES]
    return {
        "answerable_total": len(answered),
        "correct": rate(sum(1 for r in answered if r.verdict == "correct"), len(answered)),
        "false_refusal": rate(sum(1 for r in answered if r.verdict == "false_refusal"), len(answered)),
        "wrong_answer": rate(sum(1 for r in answered if r.verdict == "wrong_answer"), len(answered)),
        "wrong_citation": rate(sum(1 for r in answered if r.verdict == "wrong_citation"), len(answered)),
        "refuse_total": len(refused),
        "correct_refusal": rate(sum(1 for r in refused if r.verdict == "correct_refusal"), len(refused)),
        "hallucinations": [r.id for r in refused if r.verdict == "hallucination"],
    }


def run_questions(questions, get_hits, llm, refuse_below, max_sources, on_result=None):
    results = []
    for question in questions:
        hits = get_hits(question)
        started = time.perf_counter()
        answer = answer_question(question["question"], hits, llm, refuse_below, max_sources)
        elapsed = time.perf_counter() - started
        result = replace(evaluate_answer(question, answer), seconds=elapsed)
        results.append(result)
        if on_result:
            on_result(result)
    return results