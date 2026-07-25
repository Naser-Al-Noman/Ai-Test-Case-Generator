# AI Test Case Generator

A Streamlit web app that turns software requirements into structured test cases using the Google Gemini API. Generated cases are shown in a table and can be exported to CSV or Excel.

Each test case includes: **Test Case ID**, **Title**, **Preconditions**, **Test Steps**, **Expected Result**, **Priority** (High/Medium/Low), and **Type** (Positive/Negative/Edge).

## Setup

1. **Clone the repo** (or open this project folder).

2. **Create a virtual environment** (recommended):

   ```bash
   python -m venv venv
   ```

   - Windows: `venv\Scripts\activate`
   - macOS/Linux: `source venv/bin/activate`

3. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

4. **Run the app**:

   ```bash
   streamlit run app.py
   ```

The app opens in your browser (usually at http://localhost:8501).

## Gemini API key

You can use the app in either of these ways:

### Option A — Paste your key in the sidebar (recommended for visitors)

1. Create a free key at [Google AI Studio](https://aistudio.google.com/apikey)
2. In the app sidebar, paste the key into **Gemini API key**
3. The key is kept for your browser session only and is not written to disk

### Option B — Set a default key in `.env` (optional, for local development)

1. Copy the example env file:

   ```bash
   # Windows (PowerShell)
   Copy-Item .env.example .env

   # macOS / Linux
   cp .env.example .env
   ```

2. Edit `.env` and add your key:

   ```
   GEMINI_API_KEY=your_actual_key_here
   ```

Never commit `.env` — it is listed in `.gitignore`.

If you paste a key in the sidebar, it takes precedence over `.env` for that session.

## Verify the API connection (optional)

In the sidebar, click **Test Gemini Connection**. You should see a success message if the key is valid. The app does not call Gemini on startup.

## Project status

| Phase | Description                              | Status      |
|-------|------------------------------------------|-------------|
| 1     | Scaffolding + Streamlit UI shell         | Done        |
| 2     | Gemini API connectivity                  | Done        |
| 3     | Prompt engineering → structured JSON     | Done        |
| 4     | Parse JSON → pandas table in Streamlit   | Done        |
| 5     | Export to CSV/Excel                      | Done        |
| 6     | Error handling, loading, validation      | Done        |

## Tech stack

- [Streamlit](https://streamlit.io/) — UI
- [google-generativeai](https://ai.google.dev/) — Gemini API
- [pandas](https://pandas.pydata.org/) — tabular data
- [openpyxl](https://openpyxl.readthedocs.io/) — Excel export
- [python-dotenv](https://github.com/theskumar/python-dotenv) — env config

## Project layout

```
app.py              # Streamlit UI
gemini_client.py    # Gemini API helper (connection + generation)
utils.py            # DataFrame conversion, display, and CSV/Excel export
requirements.txt
.env.example
.gitignore
README.md
```
