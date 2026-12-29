import importlib.util

import pandas as pd
import streamlit as st

from querymate.charts import chart_for, pretty
from querymate.database import ensure_database
from querymate.local_engine import LocalEngine, NotUnderstood
from querymate.safety import QueryFailed, UnsafeQuery, run_query

EXAMPLES = ["Top 5 products by revenue", "Show monthly sales in 2025", "Average order value by city",
            "How many orders were cancelled?"]
RUPEES = {"revenue", "avg_order_value", "avg_price", "price"}

st.set_page_config(page_title="QueryMate", page_icon="🔎")


@st.cache_resource
def setup():
    db = ensure_database()
    return db, LocalEngine(db)


def get_engine(choice, local):
    if choice == "Built-in":
        return local
    from querymate.llm_engine import ClaudeEngine
    return ClaudeEngine()


def ask(engine_choice, question, db, local):
    try:
        answer = get_engine(engine_choice, local).answer(question)
        return answer, run_query(answer.sql, db), None
    except (NotUnderstood, UnsafeQuery, QueryFailed) as e:
        return None, None, str(e)
    except Exception as e:  # sign-in, network or API problem in the optional engine
        if engine_choice == "Built-in":
            raise
        return None, None, f"Claude is unavailable ({type(e).__name__}). Check your API key, or use the built-in engine."


db, local = setup()

st.title("QueryMate")
st.write("Ask about a sample online store in plain English. You get the answer and the SQL behind it.")

with st.sidebar:
    choices = ["Built-in"] + (["Claude"] if importlib.util.find_spec("anthropic") else [])
    engine_choice = st.radio("Engine", choices, help="Built-in is free and offline. Claude needs an API key and costs money.")
    st.subheader("What you can ask about")
    st.write("**Measures:** revenue, orders, units sold, average order value, customers, product prices")
    st.write("**Group by:** product, category, city, customer, month, year, payment method, status")
    st.write("**Filter by:** any city, category, product, status, payment method or date")
    st.caption("All data is made up. It covers 2024 and 2025.")


def use_example(text):
    st.session_state.question = text


for col, text in zip(st.columns(2) * 2, EXAMPLES):
    col.button(text, on_click=use_example, args=(text,), width="stretch")

question = st.text_input("Your question", key="question", placeholder="Which city has the highest revenue?", max_chars=300)

if question.strip():
    with st.spinner("Working on it..."):
        answer, result, error = ask(engine_choice, question, db, local)
    if error:
        st.warning(error)
    else:
        st.write(answer.explanation)
        df = pd.DataFrame(result.rows, columns=result.columns)
        if df.empty or df.isna().all(axis=None):
            st.info("No matching data.")
        elif df.shape == (1, 1):
            name, value = df.columns[0], df.iat[0, 0]
            text = f"{value:,}" if isinstance(value, (int, float)) or hasattr(value, "dtype") else str(value)
            st.metric(pretty(name), ("₹" if name in RUPEES else "") + text)
        else:
            chart = chart_for(df)
            if chart is not None:
                st.altair_chart(chart, width="stretch")
            money = {c: st.column_config.NumberColumn(pretty(c), format="₹%.2f") for c in df.columns if c in RUPEES}
            other = {c: pretty(c) for c in df.columns if c not in RUPEES}
            st.dataframe(df, hide_index=True, width="stretch", column_config=money | other)
            st.download_button("Download CSV", df.to_csv(index=False), "querymate.csv", "text/csv")
        if result.truncated:
            st.caption(f"Showing the first {len(df)} rows.")
        with st.expander("SQL used", expanded=True):
            st.code(answer.sql, language="sql")
            st.caption(f"Ran in {result.ms:.1f} ms, read-only.")
