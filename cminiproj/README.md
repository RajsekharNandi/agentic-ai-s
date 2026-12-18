# Phishing Email Detector (AI-36)

A Streamlit application powered by the **Groq API** and **pandas** that classifies emails as **Phishing** or **Legitimate**, returning a confidence score, structured JSON warning signs, and a practical user tip.

## Project Structure

```text
.
├── app.py                 # 8-step Streamlit detector workflow
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variable template (GROQ_API_KEY, GROQ_MODEL)
├── data/
│   └── emails.csv         # 100 synthetic test emails (50 Phishing, 50 Legitimate)
├── prompts/
│   └── classify.txt       # Prompt template with injection defenses & JSON schema
├── test-log.md            # Verification and test execution log
└── README.md              # Setup and usage documentation
```

## App Workflow (`app.py`)

1. **Upload & Preview**: Upload any CSV via `st.file_uploader` (or load the bundled `data/emails.csv` sample) and preview with `st.dataframe`.
2. **CSV Validation**: Validates that the file is non-empty and contains all 6 columns (`email_id`, `sender`, `subject`, `body`, `has_link`, `label`), displaying `st.error` otherwise.
3. **Pandas Rule Flags**: Computes `rule_flags` for urgent words, sender/link/brand domain mismatches, and `has_link=Yes`.
4. **Analyze via Groq**: Clicking **Analyze** calls Groq per email sending only `sender`, `subject`, `body[:500]`, `has_link`, and `rule_flags`.
5. **Strict JSON Parsing & Retry**: Parses `{"label", "confidence", "signs", "tip"}`; retries once on invalid JSON, then shows `st.warning` and marks `"Error"`.
6. **Pandas Evaluation Metrics**: Computes accuracy, precision, recall, confusion matrix (`pd.crosstab`), and highlights false negatives in red.
7. **Email Viewer**: Inspect any analyzed email via `st.selectbox` with highlighted warning words, predicted label, confidence, signs, and user tip.
8. **Progress & Caching**: Tracks batch progress with `st.progress` and caches results in `st.session_state`.

## AI Settings

- **Model**: `openai/gpt-oss-20b` (`temperature=0`, `max_tokens=150`)
- **API Key**: Loaded from `st.secrets["GROQ_API_KEY"]` or `.env` (`GROQ_API_KEY`) — never hardcoded.
- **Output Schema**: `{"label": "Phishing|Legitimate", "confidence": 0-100, "signs": ["..."], "tip": "max 20 words"}`

## Setup & Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure your Groq API key:
   ```bash
   copy .env.example .env
   ```
   Edit `.env` and set `GROQ_API_KEY`.
3. Launch the Streamlit app:
   ```bash
   streamlit run app.py
   ```
