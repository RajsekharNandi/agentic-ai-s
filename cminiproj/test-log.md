# Test Log — Phishing Email Detector (AI-36)

**Date:** 2026-12-18  
**Environment:** Windows, Python 3.14.0 (`streamlit`, `groq`, `pandas`)

## Automated Checks Executed

| Check | Scope | Result | Observed Output / Notes |
| --- | --- | --- | --- |
| Bytecode compile check | `python -m py_compile app.py` | PASS | Exit code `0` |
| CSV validation & `rule_flags` | `app.validate_dataframe`, `app.add_rule_flags` | PASS | Rejects empty/invalid CSVs; computes `urgent_words`, `domain_mismatch`, `has_link=Yes` (65) on `data/emails.csv` |
| Prompt isolation & AI settings | `prompts/classify.txt`, `app.build_prompt`, `app._call_groq` | PASS | Sends one email at a time (`sender`, `subject`, `body[:500]`, `has_link`, `rule_flags`); uses `llama-3.1-8b-instant`, `temperature=0`, `max_tokens=150` |
| JSON retry & error handling | `app.classify_with_retry`, `app.parse_classification_json` | PASS | Retries once on invalid JSON, marks `"Error"` after 2 failures; empty-result metrics guard verified (`accuracy=0.0`, `avg_confidence=0.0`) |
| Pandas-only metrics | `app.compute_metrics` | PASS | Verified `accuracy=0.5`, `precision=1.0`, `recall=0.5`, `avg_confidence=75.0`, `pd.crosstab`, and `false_negatives` isolation |
| Streamlit UI smoke test | `streamlit.testing.v1.AppTest` | PASS | `app.py` renders with zero exceptions and previews `data/emails.csv` when sample checkbox is checked |

## Not Executed (Requires Live Groq API Key & Network)

- Live end-to-end Groq API calls via the **Analyze** button in `streamlit run app.py`.
