# Architecture

Waznoun | وَزْنون is deliberately simple: a pure-Python core library (`waznoun/`) plus a thin Streamlit UI (`app.py`).

## Layers

1. **Ingestion** — `loader.py` reads CSV/Excel into a DataFrame; `schema.py` detects column roles (date, product, qty, price, cost, customer, store, category) from header hints plus data heuristics, with a manual mapping fallback.
2. **Cleaning** — `cleaning.py` applies an ordered, logged pipeline: type coercion, duplicate removal, invalid-row handling, formula-injection neutralization. Every step records what it changed, and the UI exposes the audit log.
3. **Analytics** — `metrics.py`, `products.py`, `customers.py` compute KPIs and segments as pure functions over the cleaned frame. No global state.
4. **Detection** — `anomaly.py` and `insights.py` compare observed series against rolling baselines and turn findings into severity-ranked, plain-language insights with evidence numbers.
5. **Forecasting** — `forecast.py` fits a small statistical baseline (trend + weekday seasonality) and refuses, with an explanation, when history is too short.
6. **Assistant** — `assistant.py` parses a question into an intent + entities, runs the matching analytics function, and formats the answer with citations to the numbers it used. Unknown intents get an honest "I can't answer that from this data" — never a guess.
7. **Export** — `reports.py` builds PDF (ReportLab, DejaVu fonts for Arabic shaping), Excel (OpenPyXL) and CSV. All spreadsheet exports are neutralized against formula injection.

## Design rules

- **No network in the core.** The only optional network path is `llm.py` (bring-your-own LLM), off by default, gated by explicit consent, aggregate-only.
- **Pure functions, testable core.** Streamlit is only a renderer; every feature is exercised headless in `tests/`.
- **Honesty over flash.** Thin data means wide forecast bands and explicit "unavailable" answers, not fabricated precision.
- **Bilingual from the start.** All UI strings live in `i18n.py` for Arabic and English; a test fails if a key is missing in either language.
