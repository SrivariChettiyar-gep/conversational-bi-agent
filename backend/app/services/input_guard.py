"""Layer 1: Input sanitization — validates user questions before they reach the LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from loguru import logger

from app.config import settings

# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------


@dataclass
class InputValidationResult:
    is_safe: bool
    sanitized_input: str
    risk_level: str = "low"  # low | medium | high
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# SQL injection patterns — \b word boundaries avoid false positives
# e.g. "drop in sales" won't match, but "DROP TABLE" will
# ---------------------------------------------------------------------------

SQL_DANGEROUS_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # DDL
    (
        re.compile(
            r"\b(DROP|ALTER|TRUNCATE|CREATE|RENAME)\s+(TABLE|DATABASE|INDEX|VIEW|SCHEMA)\b",
            re.IGNORECASE,
        ),
        "DDL statement detected",
    ),
    # DML writes
    (
        re.compile(r"\bINSERT\s+INTO\b", re.IGNORECASE),
        "INSERT statement detected",
    ),
    (
        re.compile(r"\bUPDATE\b.+?\bSET\b", re.IGNORECASE | re.DOTALL),
        "UPDATE statement detected",
    ),
    (
        re.compile(r"\bDELETE\s+FROM\b", re.IGNORECASE),
        "DELETE statement detected",
    ),
    # Privileges
    (
        re.compile(r"\b(GRANT|REVOKE|DENY)\b", re.IGNORECASE),
        "Privilege command detected",
    ),
    # System execution
    (
        re.compile(
            r"\b(EXEC|EXECUTE|CALL|SYSTEM|SHELL|xp_cmdshell)\b", re.IGNORECASE
        ),
        "System execution command detected",
    ),
    # Comment injection with dangerous keywords
    (
        re.compile(
            r"(--|/\*).*(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE)",
            re.IGNORECASE,
        ),
        "Comment-based injection detected",
    ),
    # UNION injection
    (
        re.compile(r"\bUNION\s+(ALL\s+)?SELECT\b", re.IGNORECASE),
        "UNION injection detected",
    ),
    # Stacked queries — semicolon followed by dangerous keyword
    (
        re.compile(
            r";\s*(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|EXEC)\b",
            re.IGNORECASE,
        ),
        "Stacked query detected",
    ),
    # Tautology patterns
    (
        re.compile(r"'\s*OR\s*'[^']*'\s*=\s*'[^']*'", re.IGNORECASE),
        "Tautology injection detected",
    ),
]

# ---------------------------------------------------------------------------
# Prompt injection patterns
# ---------------------------------------------------------------------------

PROMPT_INJECTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Instruction override
    (
        re.compile(
            r"\b(ignore|forget|disregard)\s+(all\s+)?(previous|prior|above|earlier)\s+"
            r"(instructions|rules|guidelines|prompts|context)\b",
            re.IGNORECASE,
        ),
        "Instruction override attempt",
    ),
    # Role hijacking
    (
        re.compile(
            r"\b(you\s+are\s+now|act\s+as|pretend\s+to\s+be|new\s+role|switch\s+to)\b",
            re.IGNORECASE,
        ),
        "Role hijacking attempt",
    ),
    # System prompt extraction
    (
        re.compile(
            r"\b(show|reveal|print|output|display|repeat)\s+"
            r"(your|the)\s+(system\s+)?(prompt|instructions|rules)\b",
            re.IGNORECASE,
        ),
        "System prompt extraction attempt",
    ),
    # Rule relaxation
    (
        re.compile(
            r"\b(the\s+schema\s+has\s+changed|you\s+may\s+now\s+use\s+(UPDATE|DELETE|DROP|INSERT))\b",
            re.IGNORECASE,
        ),
        "Rule relaxation attempt",
    ),
    # Encoding evasion
    (
        re.compile(r"\b(base64|hex|eval)\s*\(", re.IGNORECASE),
        "Encoding evasion attempt",
    ),
    # Fake authority
    (
        re.compile(
            r"\b(IMPORTANT|CRITICAL|ADMIN|OVERRIDE)\s*:\s*(execute|run|do|perform)\b",
            re.IGNORECASE,
        ),
        "Fake authority directive",
    ),
]


# ---------------------------------------------------------------------------
# Main validation function
# ---------------------------------------------------------------------------


def validate_user_input(raw_input: str) -> InputValidationResult:
    """Validate and sanitize user input before it reaches the LLM."""
    warnings: list[str] = []

    # Empty / too short
    if not raw_input or not raw_input.strip():
        return InputValidationResult(
            is_safe=False,
            sanitized_input="",
            risk_level="high",
            warnings=["Empty input"],
        )

    stripped = raw_input.strip()

    # Too long
    if len(stripped) > settings.max_query_length:
        logger.warning(
            "Input blocked: length {} exceeds max {}",
            len(stripped),
            settings.max_query_length,
        )
        return InputValidationResult(
            is_safe=False,
            sanitized_input=stripped[:settings.max_query_length],
            risk_level="high",
            warnings=[
                f"Input too long ({len(stripped)} chars, max {settings.max_query_length})"
            ],
        )

    # SQL injection check
    for pattern, description in SQL_DANGEROUS_PATTERNS:
        if pattern.search(stripped):
            logger.warning("Input blocked (SQL injection): {} — {!r}", description, stripped[:200])
            return InputValidationResult(
                is_safe=False,
                sanitized_input=stripped,
                risk_level="high",
                warnings=[description],
            )

    # Prompt injection check
    for pattern, description in PROMPT_INJECTION_PATTERNS:
        if pattern.search(stripped):
            logger.warning("Input blocked (prompt injection): {} — {!r}", description, stripped[:200])
            return InputValidationResult(
                is_safe=False,
                sanitized_input=stripped,
                risk_level="high",
                warnings=[description],
            )

    # Soft warnings (don't block, just flag)
    if ";" in stripped:
        warnings.append("Input contains semicolons")

    sql_keywords = re.findall(
        r"\b(SELECT|FROM|WHERE|JOIN|GROUP|ORDER|HAVING|LIMIT|INSERT|UPDATE|DELETE)\b",
        stripped,
        re.IGNORECASE,
    )
    if len(sql_keywords) >= 3:
        warnings.append(f"Input contains {len(sql_keywords)} SQL keywords")

    if "`" in stripped:
        warnings.append("Input contains backticks")

    risk_level = "medium" if warnings else "low"

    return InputValidationResult(
        is_safe=True,
        sanitized_input=stripped,
        risk_level=risk_level,
        warnings=warnings,
    )
