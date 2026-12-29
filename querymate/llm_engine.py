"""Optional engine that asks Claude to write the SQL.

Only the schema, the list of categories/cities and the question are sent, never
customer rows. The returned SQL is untrusted and still goes through safety.run_query.
"""
import json

from .database import CITIES, PAYMENTS, PRODUCTS, SCHEMA, STATUSES
from .local_engine import Answer, NotUnderstood

MODEL = "claude-opus-5-6"
SYSTEM = f"""You translate questions about an online store into one SQLite SELECT query.

Schema:
{SCHEMA}
Categories: {', '.join(PRODUCTS)}. Cities: {', '.join(CITIES)}.
Statuses: {', '.join(STATUSES)}. Payment methods: {', '.join(PAYMENTS)}.

Rules:
- Revenue is SUM(order_items.quantity * order_items.unit_price), not products.price.
- Exclude cancelled orders from revenue, units sold and average order value unless the question is about order status.
- Dates are ISO text. Data covers 2024-01-01 to 2025-12-31; relative dates count back from the latest order_date.
- Do not use recursive CTEs or PRAGMA.
- If the schema cannot answer the question, set can_answer to false, leave sql empty and say why in explanation.
- Otherwise explanation is one plain sentence saying what the query measures and any assumption."""
FORMAT = {
    "type": "json_schema",
    "schema": {
        "type": "object",
        "properties": {
            "can_answer": {"type": "boolean"},
            "sql": {"type": "string"},
            "explanation": {"type": "string"},
        },
        "required": ["can_answer", "sql", "explanation"],
        "additionalProperties": False,
    },
}


class ClaudeEngine:
    name = "Claude"

    def __init__(self, client=None):
        if client is None:
            import anthropic  # optional dependency
            client = anthropic.Anthropic(timeout=60.0)
        self.client = client

    def answer(self, question):
        response = self.client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            messages=[{"role": "user", "content": question}],
            output_config={"effort": "medium", "format": FORMAT},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason != "end_turn":
            raise NotUnderstood(f"Claude could not answer this ({response.stop_reason}).")
        data = json.loads("".join(b.text for b in response.content if b.type == "text"))
        if not data["can_answer"] or not data["sql"].strip():
            raise NotUnderstood(data["explanation"])
        return Answer(data["sql"].strip(), data["explanation"])
