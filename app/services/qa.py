from __future__ import annotations

import re


def tokenize_query(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9][a-z0-9\-]+", text.lower()) if len(token) > 2}


def score_event_match(question: str, event: dict) -> float:
    query_tokens = tokenize_query(question)
    haystack = " ".join(
        [
            event["title"],
            event["summary"],
            event["category"],
            event["actor_summary"],
            " ".join(event["query_terms"]),
            event["geography"],
        ]
    ).lower()
    score = 0.0
    for token in query_tokens:
        if token in haystack:
            score += 1.0
    if event["category"] in question.lower():
        score += 1.5
    return score + (event["evidence_score"] / 100.0)


def answer_question(question: str, events: list[dict], event_articles_lookup: dict[str, list[dict]]) -> tuple[str, list[dict], list[dict]]:
    ranked_events = sorted(events, key=lambda event: score_event_match(question, event), reverse=True)
    matched_events = [event for event in ranked_events if score_event_match(question, event) > 0][:3]
    if not matched_events:
        return (
            "No strong grounded match was found in the current dataset. Try a narrower question around cyber, maritime, nuclear, energy, or diplomacy.",
            [],
            [],
        )

    answer_lines = []
    citations: list[dict] = []
    for event in matched_events:
        answer_lines.append(
            f"{event['title']}: evidence score {event['evidence_score']}, category {event['category']}, geography {event['geography']}."
        )
        for article in event_articles_lookup.get(event["id"], [])[:2]:
            citations.append(article)
    answer = " ".join(answer_lines)
    unique_citations: list[dict] = []
    seen_ids: set[str] = set()
    for citation in citations:
        if citation["id"] in seen_ids:
            continue
        seen_ids.add(citation["id"])
        unique_citations.append(citation)
    return answer, matched_events, unique_citations[:5]

