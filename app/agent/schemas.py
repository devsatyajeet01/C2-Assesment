"""JSON schemas for structured LLM outputs."""

from __future__ import annotations

ROUTE_SCHEMA = {
    "name": "route",
    "schema": {
        "type": "object",
        "properties": {
            "is_knowledge_question": {"type": "boolean"},
            "sub_queries": {
                "type": "array",
                "items": {"type": "string"},
                "maxItems": 3,
            },
        },
        "required": ["is_knowledge_question", "sub_queries"],
        "additionalProperties": False,
    },
}

GRADE_SCHEMA = {
    "name": "grade",
    "schema": {
        "type": "object",
        "properties": {
            "can_answer": {"type": "boolean"},
            "reason": {"type": "string"},
        },
        "required": ["can_answer", "reason"],
        "additionalProperties": False,
    },
}

REWRITE_SCHEMA = {
    "name": "rewrite",
    "schema": {
        "type": "object",
        "properties": {
            "sub_queries": {
                "type": "array",
                "items": {"type": "string"},
                "maxItems": 3,
            },
        },
        "required": ["sub_queries"],
        "additionalProperties": False,
    },
}

ANSWER_SCHEMA = {
    "name": "answer",
    "schema": {
        "type": "object",
        "properties": {
            "answer": {"type": "string"},
            "chunk_ids": {
                "type": "array",
                "items": {"type": "string"},
            },
        },
        "required": ["answer", "chunk_ids"],
        "additionalProperties": False,
    },
}