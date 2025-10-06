import os
from typing import Optional

import streamlit as st
from dotenv import load_dotenv

from lib.db import (
    get_engine,
    test_connection,
    list_tables,
)


def get_initial_db_url() -> Optional[str]:
    # Priority: session_state > Streamlit secrets > env var
    url = st.session_state.get("db_url")
    if url:
        return url
    secret_url = st.secrets.get("DATABASE_URL") if hasattr(st, "secrets") else None
    if secret_url:
        return str(secret_url)
    return os.environ.get("DATABASE_URL")


def ensure_connection(db_url: Optional[str]) -> Optional[str]:
    if not db_url:
        return None
    try:
        engine = get_engine(db_url)
        ok, err = test_connection(engine)
        if ok:
            st.session_state["db_url"] = db_url
            return db_url
        st.error(f"Connection failed: {err}")
        return None
    except Exception as exc:
        st.error(f"Unexpected error during connection: {exc}")
        return None


def render_sidebar() -> Optional[str]:
    st.sidebar.header("Database connection")
    with st.sidebar:
        current = get_initial_db_url() or ""
        db_url = st.text_input(
            "DATABASE_URL",
            value=current,
            placeholder="e.g. postgresql+psycopg://user:pass@host:5432/dbname",
            help=(
                "SQLAlchemy URL. Examples: "
                "postgresql+psycopg://user:pass@host:5432/db, "
                "mysql+pymysql://user:pass@3306/db, "
                "sqlite:///path/to.db"
            ),
            type="default",
        )
        connect_clicked = st.button("Connect / Test", use_container_width=True)
        if connect_clicked:
            with st.spinner("Testing connection…"):
                ensured = ensure_connection(db_url)
                if ensured:
                    st.success("Connected!")
        return st.session_state.get("db_url")


def render_home():
    st.title("Market Research Dashboard")
    st.caption("Use the sidebar to connect to your database. Navigate pages from the left.")

    db_url = st.session_state.get("db_url")
    if not db_url:
        st.info(
            "No database connected yet. Add a `DATABASE_URL` in the sidebar and click Connect."
        )
        st.write(
            "Tip: You can also set `DATABASE_URL` in `.env` or `.streamlit/secrets.toml`."
        )
        return

    engine = get_engine(db_url)
    with st.spinner("Fetching tables…"):
        try:
            tables = list_tables(engine)
        except Exception as exc:
            st.error(f"Could not list tables: {exc}")
            return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Tables", value=len(tables))
    with col2:
        st.metric("Connection", value="Active")
    with col3:
        st.metric("Engine", value=engine.name)

    if not tables:
        st.warning("No tables found. Check your schema or permissions.")
        return

    st.subheader("Recent tables")
    st.write(tables[:10])
    st.success("You're all set. Open 'Overview', 'Explore', or 'SQL Lab' from the left.")


def main():
    load_dotenv(override=False)
    st.set_page_config(
        page_title="Market Research Dashboard",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    render_sidebar()
    render_home()


if __name__ == "__main__":
    main()
