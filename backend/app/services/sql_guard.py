"""Layer 3: SQL static analysis — validates LLM-generated SQL before execution."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import sqlparse
from loguru import logger

# ---------------------------------------------------------------------------
# Allowlists and blocklists
# ---------------------------------------------------------------------------

ALLOWED_TABLES: set[str] = {
    "orders",
    "order_products",
    "products",
    "aisles",
    "departments",
    "v_order_products_full",
}

BLOCKED_KEYWORDS: set[str] = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "CREATE",
    "REPLACE",
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "CALL",
    "COPY",
    "LOAD",
    "EXPORT",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "SET",
    "BEGIN",
    "COMMIT",
    "ROLLBACK",
    "SAVEPOINT",
    "INSTALL",
    "FORCE",
}

BLOCKED_FUNCTIONS: set[str] = {
    "read_csv",
    "read_csv_auto",
    "read_parquet",
    "read_json",
    "write_csv",
    "write_parquet",
    "copy_to",
    "http_get",
    "http_post",
    "system",
    "shell",
    "exec",
}

MAX_SUBQUERY_DEPTH = 3


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------


@dataclass
class SQLValidationResult:
    is_safe: bool
    sql: str
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_BLOCKED_KW_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(kw) for kw in BLOCKED_KEYWORDS) + r")\b",
    re.IGNORECASE,
)

_BLOCKED_FN_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(fn) for fn in BLOCKED_FUNCTIONS) + r")\s*\(",
    re.IGNORECASE,
)

# Matches table names after FROM / JOIN (handles optional schema prefix)
_TABLE_REF_PATTERN = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_.]*)",
    re.IGNORECASE,
)


def _extract_table_names(sql: str) -> set[str]:
    """Extract table names referenced in FROM and JOIN clauses."""
    matches = _TABLE_REF_PATTERN.findall(sql)
    tables: set[str] = set()
    for m in matches:
        # Strip optional schema prefix (e.g. main.orders → orders)
        name = m.split(".")[-1].lower()
        tables.add(name)
    return tables


def _count_select_depth(sql: str) -> int:
    """Count subquery nesting depth (number of SELECT keywords - 1)."""
    return len(re.findall(r"\bSELECT\b", sql, re.IGNORECASE)) - 1


# ---------------------------------------------------------------------------
# Main validation function
# ---------------------------------------------------------------------------


def validate_generated_sql(sql: str) -> SQLValidationResult:
    """Validate LLM-generated SQL before execution.

    Checks are run in order; first failure short-circuits.
    """
    errors: list[str] = []

    # 1. Empty check
    if not sql or not sql.strip():
        return SQLValidationResult(is_safe=False, sql="", errors=["Empty SQL"])

    # 2. Strip trailing semicolons
    cleaned = sql.strip().rstrip(";").strip()

    # 3. Parse with sqlparse — reject multiple statements
    parsed = sqlparse.parse(cleaned)
    non_empty = [s for s in parsed if s.tokens and str(s).strip()]
    if len(non_empty) > 1:
        logger.warning("SQL blocked: multiple statements detected")
        return SQLValidationResult(
            is_safe=False, sql=cleaned, errors=["Multiple SQL statements detected"]
        )

    if not non_empty:
        return SQLValidationResult(is_safe=False, sql=cleaned, errors=["Empty SQL after parsing"])

    stmt = non_empty[0]

    # 4. First keyword must be SELECT or WITH (for CTEs)
    first_token = stmt.token_first(skip_cm=True, skip_ws=True)
    if first_token is None or first_token.ttype not in (
        sqlparse.tokens.Keyword.DML,
        sqlparse.tokens.Keyword.CTE,
        sqlparse.tokens.Keyword,
    ) or first_token.normalized.upper() not in ("SELECT", "WITH"):
        logger.warning("SQL blocked: does not start with SELECT/WITH — got {!r}", str(first_token))
        return SQLValidationResult(
            is_safe=False,
            sql=cleaned,
            errors=[f"SQL must start with SELECT or WITH, got: {str(first_token)!r}"],
        )

    # 5. Scan for blocked keywords
    match = _BLOCKED_KW_PATTERN.search(cleaned)
    if match:
        kw = match.group(1).upper()
        logger.warning("SQL blocked: contains blocked keyword {}", kw)
        errors.append(f"Blocked keyword: {kw}")
        return SQLValidationResult(is_safe=False, sql=cleaned, errors=errors)

    # 6. Scan for blocked functions
    fn_match = _BLOCKED_FN_PATTERN.search(cleaned)
    if fn_match:
        fn = fn_match.group(1)
        logger.warning("SQL blocked: contains blocked function {}()", fn)
        errors.append(f"Blocked function: {fn}()")
        return SQLValidationResult(is_safe=False, sql=cleaned, errors=errors)

    # 7. Check table names against allowlist
    tables = _extract_table_names(cleaned)
    # Exclude subquery aliases — anything that appears after AS or in a CTE
    # Simple heuristic: only flag names that are NOT in the allowlist and NOT
    # plausible aliases (single-letter or short names used after AS).
    cte_aliases = set(
        m.lower()
        for m in re.findall(r"\bAS\s*\(\s*SELECT\b", cleaned, re.IGNORECASE)
    )
    # Also capture CTE names: WITH name AS (...)
    cte_names = set(
        m.lower()
        for m in re.findall(r"\bWITH\s+(\w+)\s+AS\b", cleaned, re.IGNORECASE)
    )
    # Subquery aliases: ) alias or ) AS alias
    subquery_aliases = set(
        m.lower()
        for m in re.findall(r"\)\s+(?:AS\s+)?(\w+)", cleaned, re.IGNORECASE)
    )
    known_aliases = cte_aliases | cte_names | subquery_aliases

    unknown = tables - ALLOWED_TABLES - known_aliases
    if unknown:
        logger.warning("SQL blocked: references unknown tables {}", unknown)
        errors.append(f"Unknown table(s): {', '.join(sorted(unknown))}")
        return SQLValidationResult(is_safe=False, sql=cleaned, errors=errors)

    # 8. Check subquery depth
    depth = _count_select_depth(cleaned)
    if depth > MAX_SUBQUERY_DEPTH:
        logger.warning("SQL blocked: subquery depth {} exceeds max {}", depth, MAX_SUBQUERY_DEPTH)
        errors.append(
            f"Subquery depth {depth} exceeds maximum of {MAX_SUBQUERY_DEPTH}"
        )
        return SQLValidationResult(is_safe=False, sql=cleaned, errors=errors)

    # 9. String concatenation + dangerous keywords
    if "||" in cleaned:
        concat_danger = re.search(
            r"\|\|.*\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE)\b",
            cleaned,
            re.IGNORECASE,
        )
        if concat_danger:
            logger.warning("SQL blocked: string concatenation with dangerous keyword")
            errors.append("String concatenation combined with dangerous keyword")
            return SQLValidationResult(is_safe=False, sql=cleaned, errors=errors)

    return SQLValidationResult(is_safe=True, sql=cleaned, errors=[])
