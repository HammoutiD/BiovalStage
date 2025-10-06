import os
import streamlit as st
import pandas as pd

from lib.db import get_engine, list_schemas, list_tables, get_table_preview


def ensure_db_url() -> str | None:
    return st.session_state.get("db_url") or os.environ.get("DATABASE_URL")


def main():
    st.title("Overview")
    db_url = ensure_db_url()
    if not db_url:
        st.info("Connect to your database on the Home page to continue.")
        return

    engine = get_engine(db_url)

    with st.expander("Schemas", expanded=False):
        schemas = list_schemas(engine)
        schema = st.selectbox("Schema (optional)", options=["<all>"] + schemas, index=0)
        selected_schema = None if schema == "<all>" else schema

    st.subheader("Tables and Views")
    with st.spinner("Listing…"):
        names = list_tables(engine, schema=selected_schema)

    search = st.text_input("Filter by name", placeholder="type to filter…")
    filtered = [n for n in names if search.lower() in n.lower()] if search else names

    if not filtered:
        st.warning("No objects found.")
        return

    st.dataframe(pd.DataFrame({"name": filtered}), use_container_width=True, hide_index=True)

    st.subheader("Preview")
    table = st.selectbox("Choose a table to preview", options=filtered)
    limit = st.slider("Preview rows", min_value=10, max_value=1000, value=50, step=10)

    with st.spinner("Loading preview…"):
        try:
            df = get_table_preview(engine, table, limit=limit)
        except Exception as exc:
            st.error(f"Failed to fetch preview: {exc}")
            return

    st.caption(f"Showing up to {limit} rows from {table}.")
    st.dataframe(df, use_container_width=True)
    st.download_button(
        "Download CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=f"{table.replace('.', '_')}_preview.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    main()
