import os
from typing import Optional

import altair as alt
import pandas as pd
import streamlit as st

from lib.db import (
    build_agg_query,
    classify_columns,
    get_columns,
    get_engine,
    list_tables,
    run_query_df,
)


def ensure_db_url() -> Optional[str]:
    return st.session_state.get("db_url") or os.environ.get("DATABASE_URL")


def main():
    st.title("Explore")
    db_url = ensure_db_url()
    if not db_url:
        st.info("Connect to your database on the Home page to continue.")
        return

    engine = get_engine(db_url)

    with st.container():
        with st.spinner("Loading tables…"):
            tables = list_tables(engine)
        if not tables:
            st.warning("No tables found.")
            return

    left, right = st.columns([2, 3])

    with left:
        table = st.selectbox("Table", options=tables)
        cols = get_columns(engine, table)
        numeric, datetime_cols, categorical = classify_columns(cols)

        st.markdown("**Group by**")
        group_by = st.selectbox(
            "Dimension (optional)", options=["<none>"] + categorical + datetime_cols, index=0
        )
        group_by = None if group_by == "<none>" else group_by

        st.markdown("**Aggregation**")
        agg = st.selectbox("Metric", options=["COUNT", "SUM", "AVG", "MIN", "MAX"], index=0)
        agg_col = None
        if agg != "COUNT":
            candidates = numeric or categorical  # fallback
            agg_col = st.selectbox("Column", options=candidates)

        st.markdown("**Filters**")
        where_clause = st.text_input(
            "SQL WHERE clause (without 'WHERE')",
            placeholder="e.g. country = 'US' AND amount > 0",
            help="Optional advanced filter. Keep it simple and portable across dialects.",
        )

        limit = st.slider("Row limit", min_value=100, max_value=10000, value=1000, step=100)

        run = st.button("Run", type="primary", use_container_width=True)

    with right:
        if run:
            try:
                sql = build_agg_query(
                    engine=engine,
                    table=table,
                    group_by=group_by,
                    agg=agg,
                    agg_col=agg_col,
                    where_clause=where_clause or None,
                    limit=limit,
                )
                with st.expander("Generated SQL", expanded=False):
                    st.code(sql, language="sql")
                with st.spinner("Querying…"):
                    df = run_query_df(engine, sql)
                if df.empty:
                    st.info("No data returned.")
                else:
                    # If grouped, expect two columns: group_key, metric
                    if "group_key" in df.columns:
                        chart = (
                            alt.Chart(df)
                            .mark_bar()
                            .encode(
                                x=alt.X("group_key:N", title=group_by or "All"),
                                y=alt.Y("metric:Q", title=f"{agg} {agg_col or ''}".strip()),
                                tooltip=list(df.columns),
                            )
                            .properties(height=400)
                        )
                    else:
                        chart = (
                            alt.Chart(df)
                            .mark_bar()
                            .encode(
                                x=alt.X("metric:Q", title=f"{agg} {agg_col or ''}".strip()),
                                tooltip=list(df.columns),
                            )
                            .properties(height=400)
                        )
                    st.altair_chart(chart, use_container_width=True)
                    st.dataframe(df, use_container_width=True)
                    st.download_button(
                        "Download CSV",
                        data=df.to_csv(index=False).encode("utf-8"),
                        file_name="explore_result.csv",
                        mime="text/csv",
                    )
            except Exception as exc:
                st.error(f"Failed to run exploration: {exc}")


if __name__ == "__main__":
    main()
