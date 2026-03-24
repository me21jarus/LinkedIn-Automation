"""Shared constants for scheduling and categories."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CategorySpec:
    key: str
    label: str
    query: str
    hour: int
    minute: int = 0


CATEGORY_SPECS: dict[str, CategorySpec] = {
    "programming_languages": CategorySpec(
        key="programming_languages",
        label="Programming Languages",
        query="programming languages trend OR python OR javascript OR java OR rust",
        hour=10,
        minute=0,
    ),
    "ai_news": CategorySpec(
        key="ai_news",
        label="AI News",
        query="artificial intelligence OR generative ai OR llm OR openai OR google deepmind",
        hour=18,
        minute=0,
    ),
    "mnc_news": CategorySpec(
        key="mnc_news",
        label="MNC News",
        query="Microsoft OR Google OR Amazon OR Meta OR Apple OR global tech company",
        hour=2,
        minute=0,
    ),
}
