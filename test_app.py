"""Presses the page's buttons without a browser. Needs TEST_DATABASE_URL."""
import os

import psycopg
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest


@pytest.fixture
def page(monkeypatch):
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    monkeypatch.setenv("DATABASE_URL", url)
    st.cache_data.clear()
    return AppTest.from_file("app.py", default_timeout=60).run()


def press(page, name, kp, ki):
    page.text_input[0].set_value(name)
    page.number_input[0].set_value(kp)
    page.number_input[1].set_value(ki)
    page.button[0].click()
    return page.run()


def test_good_then_bad(page):
    assert not page.exception
    n = len(page.dataframe[0].value)
    press(page, "good", 0.002, 0.015)
    assert not page.exception and "PASS" in page.sidebar.success[0].value
    press(page, "bad", 0.0005, 0.05)
    assert not page.exception and "FAIL" in page.sidebar.error[0].value
    table = page.dataframe[0].value
    assert len(table) == n + 2 and list(table["Version"][:2]) == ["bad", "good"]


def test_empty_name_saves_nothing(page):
    n = len(page.dataframe[0].value)
    press(page, "  ", 0.002, 0.015)
    assert "name" in page.sidebar.error[0].value and len(page.dataframe[0].value) == n


def test_no_database(page, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:hidden@127.0.0.1:1/x")
    st.cache_data.clear()
    page.run()
    assert not page.exception and "hidden" not in page.error[0].value
    st.cache_data.clear()


@pytest.fixture
def public(monkeypatch):
    url = os.environ.get("TEST_DATABASE_URL_READONLY")
    if not url:
        pytest.skip("TEST_DATABASE_URL_READONLY not set")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL_READONLY", url)
    st.cache_data.clear()
    yield AppTest.from_file("app.py", default_timeout=60).run()
    st.cache_data.clear()


def test_public_page_saves_nothing(public):
    def saved():
        with psycopg.connect(os.environ["TEST_DATABASE_URL_READONLY"]) as c:
            return c.execute("SELECT count(*) FROM run").fetchone()
    before = saved()
    assert not public.exception and not public.error
    for i in range(7):                    # more than MAX_OWN
        press(public, f"visitor {i}", 0.0005, 0.05)
        assert not public.exception and "FAIL" in public.sidebar.error[0].value
    assert list(public.dataframe[0].value["Run"]).count("yours") == 5
    assert saved() == before


@pytest.mark.parametrize("sql", [
    "INSERT INTO sample VALUES (1, 999999, 0, 0)", "DELETE FROM run",
    "UPDATE run SET passed = true", "DROP TABLE sample",
    "CREATE TABLE x (i int)", 'SELECT * FROM neon_auth."user"'])
def test_public_role_is_limited(sql):
    url = os.environ.get("TEST_DATABASE_URL_READONLY")
    if not url:
        pytest.skip("TEST_DATABASE_URL_READONLY not set")
    with psycopg.connect(url) as c:
        c.execute("SET TRANSACTION READ WRITE")      # so only the rights can refuse
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute(sql)
