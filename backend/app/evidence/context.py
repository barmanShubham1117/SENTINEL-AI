import json

from app.evidence.models import Evidence


def compact_evidence_content(evidence: Evidence) -> str:
    try:
        payload = json.loads(evidence.content)
    except json.JSONDecodeError:
        return evidence.content
    if not isinstance(payload, dict):
        return evidence.content

    if (
        evidence.source_type == "market_data"
        and isinstance(payload.get("included_recent_bars"), list)
    ):
        bars = payload["included_recent_bars"]
        retained_bars = bars[-5:]
        compacted: dict[str, object] = {
            key: payload[key]
            for key in (
                "symbol",
                "source",
                "retrieved_at",
                "market_timestamp",
                "period",
                "interval",
                "observation_count",
                "data_quality",
            )
            if key in payload
        }
        compacted["included_recent_bars"] = retained_bars
        compacted["omitted_recent_bar_count"] = len(bars) - len(retained_bars)

        quote = payload.get("quote")
        if isinstance(quote, dict):
            compact_quote = {
                key: quote[key]
                for key in (
                    "symbol",
                    "price",
                    "change",
                    "change_percent",
                    "price_type",
                    "source",
                    "retrieved_at",
                    "market_timestamp",
                )
                if key in quote
            }
            company = quote.get("company")
            if isinstance(company, dict):
                compact_quote["company"] = {
                    key: company[key]
                    for key in (
                        "symbol",
                        "name",
                        "exchange",
                        "currency",
                        "sector",
                        "industry",
                    )
                    if key in company
                }
            compacted["quote"] = compact_quote
        return json.dumps(compacted, ensure_ascii=False, separators=(",", ":"))

    if evidence.source_type == "derived_analysis":

        def remove_empty_series_values(value: object) -> object:
            if isinstance(value, dict):
                return {
                    key: remove_empty_series_values(item)
                    for key, item in value.items()
                    if not (key == "values" and item is None)
                }
            if isinstance(value, list):
                return [remove_empty_series_values(item) for item in value]
            return value

        compacted_payload = remove_empty_series_values(payload)
        return json.dumps(
            compacted_payload,
            ensure_ascii=False,
            separators=(",", ":"),
        )

    return evidence.content
