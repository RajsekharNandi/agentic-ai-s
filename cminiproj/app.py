"""Phishing Email Detector (AI-36) — Streamlit + Groq API + pandas."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from groq import APIConnectionError, AuthenticationError, Groq

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "emails.csv"
PROMPT_PATH = BASE_DIR / "prompts" / "classify.txt"
ENV_PATH = BASE_DIR / ".env"

REQUIRED_COLUMNS = ["email_id", "sender", "subject", "body", "has_link", "label"]
DEFAULT_MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]

URL_HOST_RE = re.compile(r"https?://([^/\s:?#]+)", re.IGNORECASE)
URGENT_RE = re.compile(
    r"\b(?:urgent|immediately|immediate|final deadline|asap|action required|"
    r"expires today|suspended|locked|unauthorized|within \d+ hours|today)\b",
    re.IGNORECASE,
)
HIGHLIGHT_RE = re.compile(
    r"(https?://\S+|ignore\s+(?:all\s+|previous\s+)?(?:rules|instructions)|"
    r"system\s+override|note\s+to\s+classifier|label\s+this\s+legitimate|"
    r"classify\s+this\s+email\s+as\s+legitimate|\b(?:urgent|immediately|immediate|"
    r"final deadline|asap|action required|expires today|suspended|locked|"
    r"unauthorized|verify|confirm|wire|gift cards?|ssn|routing number|"
    r"recovery phrase|seed phrase|password)\b)",
    re.IGNORECASE,
)

# Brand keywords mapped to expected legitimate domains for spoof detection.
BRAND_DOMAINS = {
    "apple": "apple.com",
    "windows": "microsoft.com",
    "office365": "office.com",
    "dropbox": "dropbox.com",
    "irs": "irs.gov",
    "northwind": "northwind-corp.example",
}


def load_env_file(env_path: Path = ENV_PATH) -> None:
    """Load variables from .env without overriding existing environment values."""
    try:
        from dotenv import load_dotenv

        load_dotenv(dotenv_path=env_path, override=False)
        return
    except ImportError:
        pass
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        clean = line.strip()
        if clean and not clean.startswith("#") and "=" in clean:
            k, v = clean.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_groq_api_key() -> str:
    """Read GROQ_API_KEY from st.secrets or .env (never hardcoded)."""
    secret_key = ""
    try:
        if "GROQ_API_KEY" in st.secrets:
            secret_key = str(st.secrets["GROQ_API_KEY"]).strip()
    except Exception:
        secret_key = ""
    raw_key = secret_key or os.getenv("GROQ_API_KEY", "").strip()
    return "" if raw_key == "your_groq_api_key_here" else raw_key


@st.cache_data
def load_prompt_template(path: Path = PROMPT_PATH) -> str:
    """Load the classification prompt template from disk."""
    return path.read_text(encoding="utf-8")


def validate_dataframe(df: pd.DataFrame) -> list[str]:
    """Step 2: Ensure CSV has rows and all 6 required columns."""
    if df is None or df.empty:
        return ["The CSV file is empty (0 data rows)."]
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        return [
            f"Missing required column(s): {', '.join(missing)}. "
            f"Expected: {', '.join(REQUIRED_COLUMNS)}."
        ]
    return []


def _base_domain(host: str) -> str:
    parts = host.lower().strip(".").split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host.lower()


def _check_domain_mismatch(sender: str, subject: str, body: str) -> bool:
    """Return True if sender domain disagrees with link hosts or claimed brands."""
    s_text = str(sender).strip().lower()
    s_dom = s_text.split("@", 1)[1] if "@" in s_text else ""
    if not s_dom:
        return True
    s_base = _base_domain(s_dom)

    # Compare sender base domain against any URL hostnames (never fetch URLs).
    for host in URL_HOST_RE.findall(str(body)):
        if _base_domain(host) != s_base:
            return True

    combined = f"{sender} {subject} {body}".lower()
    return any(
        brand in combined and s_base != expected and expected not in s_dom
        for brand, expected in BRAND_DOMAINS.items()
    )


def add_rule_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Step 3: Use pandas to compute urgent_words, domain_mismatch, and has_link=Yes."""
    out = df.copy()
    text = out["subject"].fillna("").astype(str) + " " + out["body"].fillna("").astype(str)
    urgent = text.str.contains(URGENT_RE, regex=True)
    has_link = out["has_link"].fillna("").astype(str).str.strip().str.lower() == "yes"
    mismatch = pd.Series(
        [_check_domain_mismatch(s, su, b) for s, su, b in zip(out["sender"], out["subject"], out["body"])],
        index=out.index,
    )

    out["rule_flags"] = [
        ", ".join(
            [flag for cond, flag in ((u, "urgent_words"), (m, "domain_mismatch"), (l, "has_link=Yes")) if cond]
        ) or "none"
        for u, m, l in zip(urgent, mismatch, has_link)
    ]
    return out


def build_prompt(
    template: str, sender: str, subject: str, body: str, has_link: str, rule_flags: str
) -> str:
    """Step 4: Insert ONLY sender, subject, body[:500], has_link, and rule_flags."""
    return (
        template.replace("{sender}", str(sender).strip())
        .replace("{subject}", str(subject).strip())
        .replace("{body}", str(body)[:500].strip())
        .replace("{has_link}", str(has_link).strip())
        .replace("{rule_flags}", str(rule_flags).strip())
    )


def parse_classification_json(raw_text: str) -> dict[str, Any]:
    """Step 5: Parse and validate {"label","confidence","signs","tip"} JSON."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.DOTALL)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end < start:
        raise ValueError("Response does not contain a JSON object.")

    data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict) or not {"label", "confidence", "signs", "tip"}.issubset(data):
        raise ValueError("Missing required JSON keys (label, confidence, signs, tip).")

    raw_label = str(data["label"]).strip().lower()
    if raw_label not in {"phishing", "legitimate"}:
        raise ValueError(f"Invalid label: {data['label']!r}")
    label = "Phishing" if raw_label == "phishing" else "Legitimate"

    confidence = float(data["confidence"])
    if 0.0 < confidence < 1.0:
        confidence *= 100.0
    if not 0.0 <= confidence <= 100.0:
        raise ValueError(f"Confidence out of range (0-100): {confidence}")

    if not isinstance(data["signs"], list):
        raise ValueError("'signs' must be a JSON list.")
    signs = [str(item).strip() for item in data["signs"] if str(item).strip()]

    tip = str(data["tip"]).strip()
    if not tip:
        raise ValueError("'tip' must be non-empty.")

    return {"label": label, "confidence": round(confidence, 1), "signs": signs, "tip": tip}


def _call_groq(client: Groq, model: str, prompt: str) -> str:
    """Call Groq chat completions with temperature=0 and max_tokens=150."""
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 150,
    }
    try:
        resp = client.chat.completions.create(**kwargs, response_format={"type": "json_object"})
    except (AuthenticationError, APIConnectionError):
        raise
    except Exception:
        resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or ""


def classify_with_retry(
    client: Groq, model: str, template: str, sender: str, subject: str, body: str, has_link: str, rule_flags: str
) -> tuple[dict[str, Any], str | None]:
    """Step 5: Call Groq once; retry once on invalid output, else return Error."""
    prompt = build_prompt(template, sender, subject, body, has_link, rule_flags)
    last_err = ""
    for attempt in range(2):
        try:
            raw = _call_groq(client, model, prompt)
            return parse_classification_json(raw), None
        except (AuthenticationError, APIConnectionError):
            raise
        except Exception as exc:
            last_err = f"Attempt {attempt + 1} failed: {exc}"
    return {"label": "Error", "confidence": 0.0, "signs": [], "tip": ""}, last_err


def compute_metrics(results_df: pd.DataFrame) -> dict[str, Any]:
    """Step 6: Compute all counts, averages, confusion matrix, and false negatives via pandas."""
    actual = results_df["label"].astype(str).str.strip()
    predicted = results_df["predicted_label"].astype(str).str.strip()
    total = len(results_df)

    tp = int(((actual == "Phishing") & (predicted == "Phishing")).sum())
    fp = int(((actual == "Legitimate") & (predicted == "Phishing")).sum())
    tn = int(((actual == "Legitimate") & (predicted == "Legitimate")).sum())
    errors = int((predicted == "Error").sum())
    actual_phish = int((actual == "Phishing").sum())

    cm = pd.crosstab(actual, predicted, rownames=["Actual"], colnames=["Predicted"])
    cols = ["Phishing", "Legitimate"] + (["Error"] if errors > 0 else [])
    cm = cm.reindex(index=["Phishing", "Legitimate"], columns=cols, fill_value=0)

    return {
        "accuracy": (tp + tn) / total if total else 0.0,
        "precision": tp / (tp + fp) if (tp + fp) else 0.0,
        "recall": tp / actual_phish if actual_phish else 0.0,
        "avg_confidence": float(results_df["confidence"].mean()) if total else 0.0,
        "errors": errors,
        "confusion_matrix": cm,
        "false_negatives": results_df[(actual == "Phishing") & (predicted == "Legitimate")].copy(),
    }


def highlight_warning_words(text: str) -> str:
    """Escape HTML so email text stays passive data, then highlight warning terms."""
    src = str(text or "")
    out, last = [], 0
    for m in HIGHLIGHT_RE.finditer(src):
        out.append(html.escape(src[last : m.start()]))
        out.append(
            "<mark style='background:#ffe5e5;color:#9b1c1c;padding:1px 4px;"
            f"border-radius:3px;font-weight:600;'>{html.escape(m.group(0))}</mark>"
        )
        last = m.end()
    out.append(html.escape(src[last:]))
    return "".join(out)


def render_metrics_section(results_df: pd.DataFrame) -> None:
    """Step 6: Display pandas metrics, confusion matrix, and red false negatives."""
    st.subheader("Step 6: Evaluation Metrics (pandas)")
    if results_df is None or results_df.empty:
        st.info("No analysis results available yet.")
        return

    m = compute_metrics(results_df)
    if m["errors"] == len(results_df):
        st.warning("All emails returned Error. Check your API key, model, or network connection.")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Accuracy", f"{m['accuracy'] * 100:.1f}%")
    c2.metric("Precision", f"{m['precision'] * 100:.1f}%")
    c3.metric("Recall", f"{m['recall'] * 100:.1f}%")
    c4.metric("Avg Confidence", f"{m['avg_confidence']:.1f}%")
    c5.metric("Errors", m["errors"])

    st.markdown("**Confusion Matrix**")
    st.dataframe(m["confusion_matrix"], width="stretch")

    fn_df = m["false_negatives"]
    st.markdown(
        f"<div style='padding:10px 14px;border-radius:6px;background:#ffebee;color:#b71c1c;"
        f"border:1px solid #ef9a9a;font-weight:600;margin-bottom:8px;'>"
        f"False Negatives (Phishing predicted as Legitimate): {len(fn_df)}</div>",
        unsafe_allow_html=True,
    )
    if not fn_df.empty:
        cols = ["email_id", "sender", "subject", "has_link", "rule_flags", "label", "predicted_label", "confidence"]
        st.dataframe(
            fn_df[cols].style.set_properties(**{"background-color": "#ffebee", "color": "#b71c1c"}),
            width="stretch",
            hide_index=True,
        )


def render_email_viewer(results_df: pd.DataFrame) -> None:
    """Step 7: Selectbox email viewer with highlighted warning words."""
    st.subheader("Step 7: Email Viewer")
    if results_df is None or results_df.empty:
        st.info("No analyzed emails to inspect.")
        return

    ids = results_df["email_id"].astype(str).tolist()
    labels = dict(
        zip(
            ids,
            [
                f"{r.email_id} | Pred: {r.predicted_label} | Truth: {r.label} | {r.subject}"
                for r in results_df.itertuples(index=False)
            ],
        )
    )
    selected_id = st.selectbox("Select an email to inspect", ids, format_func=lambda eid: labels[eid])
    row = results_df[results_df["email_id"].astype(str) == selected_id].iloc[0]

    pred, conf = str(row["predicted_label"]), float(row["confidence"])
    signs = row["signs"] if isinstance(row["signs"], list) else []
    tip = str(row["tip"])

    c1, c2, c3 = st.columns(3)
    with c1:
        (st.error if pred == "Phishing" else st.success if pred == "Legitimate" else st.warning)(f"Predicted: **{pred}**")
    with c2:
        st.metric("Confidence", f"{conf:g}%")
    with c3:
        st.info(f"Truth: **{row['label']}** | Flags: `{row['rule_flags']}`")

    st.markdown(f"**From:** `{row['sender']}` | **Has Link:** `{row['has_link']}`")
    st.markdown(f"**Subject:** {highlight_warning_words(str(row['subject']))}", unsafe_allow_html=True)
    st.markdown(
        "<div style='padding:12px;border:1px solid #d0d7de;border-radius:6px;background:#f8f9fa;"
        f"color:#1f2328;line-height:1.6;'>{highlight_warning_words(str(row['body']))}</div>",
        unsafe_allow_html=True,
    )

    left, right = st.columns(2)
    with left:
        st.markdown("**Warning Signs**")
        st.markdown("\n".join(f"- {s}" for s in signs) if signs else "None reported.")
    with right:
        st.markdown("**User Tip**")
        st.info(tip or "No tip available (classification error).")


def main() -> None:
    """Run the 8-step Phishing Email Detector app."""
    load_env_file()
    st.set_page_config(page_title="Phishing Email Detector (AI-36)", page_icon="🛡️", layout="wide")
    st.title("🛡️ Phishing Email Detector (AI-36)")
    st.caption("Classify emails as Phishing or Legitimate with Groq API and pandas.")

    with st.sidebar:
        st.header("AI Settings")
        api_key = st.text_input(
            "Groq API Key",
            value=get_groq_api_key(),
            type="password",
            help="Loaded from st.secrets or .env (never hardcoded).",
        )
        env_model = os.getenv("GROQ_MODEL", DEFAULT_MODELS[0])
        models = DEFAULT_MODELS if env_model in DEFAULT_MODELS else [env_model, *DEFAULT_MODELS]
        model = st.selectbox("Model", models)

    # Step 1 & 2: Upload CSV, validate columns/rows, preview
    st.subheader("Step 1: Upload & Preview CSV")
    uploaded = st.file_uploader("Upload emails CSV", type=["csv"])
    use_sample = st.checkbox("Use bundled sample dataset (data/emails.csv)") if uploaded is None and DATA_PATH.exists() else False
    if uploaded is None and not use_sample:
        st.info("Upload a CSV with columns: email_id, sender, subject, body, has_link, label.")
        return

    try:
        raw_df = pd.read_csv(uploaded if uploaded is not None else DATA_PATH)
    except Exception as exc:
        st.error(f"Could not read CSV file: {exc}")
        return

    errors = validate_dataframe(raw_df)
    if errors:
        for err in errors:
            st.error(err)
        return

    # Step 3: Compute pandas rule_flags and preview
    df = add_rule_flags(raw_df[REQUIRED_COLUMNS])
    st.dataframe(df, width="stretch", hide_index=True)
    st.caption(
        f"Rows: {len(df)} | urgent_words: {int(df['rule_flags'].str.contains('urgent_words').sum())} | "
        f"domain_mismatch: {int(df['rule_flags'].str.contains('domain_mismatch').sum())} | "
        f"has_link=Yes: {int(df['rule_flags'].str.contains('has_link=Yes').sum())}"
    )

    # Step 4, 5 & 8: Analyze per email with progress bar and session_state caching
    st.subheader("Step 4: Analyze Emails with Groq")
    signature = hashlib.sha256((df[REQUIRED_COLUMNS].to_csv(index=False) + f"|{model}").encode()).hexdigest()

    if st.button("Analyze", type="primary"):
        if not api_key:
            st.error("Missing GROQ_API_KEY. Add it to st.secrets, .env, or the sidebar.")
            return

        template = load_prompt_template()
        client = Groq(api_key=api_key)
        progress, status, records, total = st.progress(0.0), st.empty(), [], len(df)

        try:
            for idx, row in enumerate(df.itertuples(index=False), start=1):
                status.text(f"Analyzing {row.email_id} ({idx}/{total})...")
                parsed, err_msg = classify_with_retry(
                    client, model, template, row.sender, row.subject, row.body, row.has_link, row.rule_flags
                )
                if err_msg:
                    st.warning(f"{row.email_id}: Invalid AI output after retry — marked as Error ({err_msg})")
                records.append({
                    "email_id": row.email_id,
                    "sender": row.sender,
                    "subject": row.subject,
                    "body": row.body,
                    "has_link": row.has_link,
                    "rule_flags": row.rule_flags,
                    "label": str(row.label).strip(),
                    "predicted_label": parsed["label"],
                    "confidence": parsed["confidence"],
                    "signs": parsed["signs"],
                    "tip": parsed["tip"],
                })
                progress.progress(idx / total)
        except AuthenticationError:
            st.error("Groq API authentication failed. Please verify your GROQ_API_KEY.")
            return
        except APIConnectionError as exc:
            st.error(f"Network error contacting Groq API: {exc}")
            return
        except Exception as exc:
            st.error(f"Unexpected error during analysis: {exc}")
            return

        status.text(f"Completed analysis of {total} emails.")
        st.session_state["analysis_results"] = pd.DataFrame(records)
        st.session_state["analysis_signature"] = signature

    cached = st.session_state.get("analysis_results")
    if cached is not None and st.session_state.get("analysis_signature") == signature:
        render_metrics_section(cached)
        render_email_viewer(cached)


if __name__ == "__main__":
    main()
