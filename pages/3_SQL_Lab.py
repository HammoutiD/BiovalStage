import os
from datetime import datetime
from typing import Optional

import streamlit as st

from lib.db import get_engine, run_query_df


HISTORY_KEY = "sql_history"


def ensure_db_url() -> Optional[str]:
    return st.session_state.get("db_url") or os.environ.get("DATABASE_URL")


def push_history(sql: str):
    history = st.session_state.get(HISTORY_KEY, [])
    history.insert(0, {"sql": sql, "ts": datetime.utcnow().isoformat()})
    st.session_state[HISTORY_KEY] = history[:20]


def main():
    st.title("SQL Lab")
    db_url = ensure_db_url()
    if not db_url:
        st.info("Connect to your database on the Home page to continue.")
        return

    engine = get_engine(db_url)

    default_sql = st.session_state.get("last_sql") or "SELECT 1 AS one"  # harmless default
    sql = st.text_area(
        "SQL",
        value=default_sql,
        height=220,
        placeholder="Write a SELECT query…",
    )

    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        run_clicked = st.button("Run", type="primary")
    with col2:
        clear_clicked = st.button("Clear")
    with col3:
        limit_hint = st.text_input(
            "Optional LIMIT (appended for SELECT without LIMIT)", value="1000"
        )

    if clear_clicked:
        st.session_state.pop("last_sql", None)
        st.session_state.pop(HISTORY_KEY, None)
        st.experimental_rerun()

    if run_clicked and sql.strip():
        st.session_state["last_sql"] = sql
        final_sql = sql
        try:
            if sql.strip().lower().startswith("select") and " limit " not in sql.lower():
                try:
                    lim = int(limit_hint)
                    final_sql = f"{sql.strip()} LIMIT {lim}"
                except Exception:
                    pass
            with st.spinner("Running query…"):
                df = run_query_df(engine, final_sql)
            push_history(final_sql)
            st.caption("Result")
            st.dataframe(df, use_container_width=True)
            st.download_button(
                "Download CSV",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name="sql_lab_result.csv",
                mime="text/csv",
            )
        except Exception as exc:
            st.error(f"Query failed: {exc}")

    st.subheader("History")
    history = st.session_state.get(HISTORY_KEY, [])
    for item in history:
        with st.expander(item["ts"]):
            st.code(item["sql"], language="sql")


if __name__ == "__main__":
    main()
