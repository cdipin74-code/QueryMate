# QueryMate

**[Try the live demo](https://cdipin74-code-querymate-app-obutg2.streamlit.app/)** (it may take a moment to wake up)

Ask a store database questions in plain English. QueryMate writes the SQL, runs it safely, and shows the answer as a number, table or chart.

> "Which city has the highest revenue?" → SQL → answer, with the SQL shown

## Run it

```
pip install -r requirements.txt
python -m streamlit run app.py
```

The sample database (192 customers, 3,000 orders, all made up) is created on first run.

## How it works

```
question → engine (built-in or Claude) → SQL → safety layer → SQLite → number / table / chart
```

| File | Job |
|---|---|
| `querymate/local_engine.py` | Turns a question into SQL with rules. Free and offline. |
| `querymate/llm_engine.py` | Optional: asks Claude to write the SQL. |
| `querymate/safety.py` | Runs SQL with read-only access, allowed tables and functions, a time limit and a row limit. |
| `querymate/charts.py` | Picks a bar chart, line chart or no chart. |
| `querymate/database.py` | Creates the sample data. |
| `evaluation/` | Benchmark questions with hand-written correct SQL. |

If the built-in engine does not understand a word, it refuses instead of guessing.

## Results

Built-in engine, compared with the results of hand-written SQL:

| Question set | Right | Refused | Wrong |
|---|---|---|---|
| Development (13) | 13 | 0 | 0 |
| Held-out (30) | 23 (77%) | 7 | 0 |

"Right" includes 5 held-out questions that should be refused, such as "What is our profit margin?". The held-out questions were written before the engine was first run and were not used to tune it. This is a small benchmark on one database, so it does not show how the engine would do on other data. The Claude engine has not been scored yet.

```
python evaluation/run_eval.py
python -m pytest
```

## Optional: Claude engine

`pip install anthropic`, then sign in, and "Claude" appears in the sidebar:

```
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

API calls cost money. The schema, the lists of cities, categories, statuses and payment methods, and your question are sent; customer rows are not. The model used, Claude Opus 5.6, requires 30-day data retention. Do not put a key in a public deployment without a spending limit.

## Limits

- The built-in engine handles one measure, up to two groupings, filters and rankings. It cannot do percentages, "more than X" or "never ordered".
- It is written for this database. A new schema needs new rules.
