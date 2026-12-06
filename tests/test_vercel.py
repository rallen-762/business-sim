"""Hosting-on-Vercel guards: the static copy is current, the entry point works,
and a live site cannot start on the placeholder secrets."""
import hashlib
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _tree(base):
    return {p.relative_to(base).as_posix(): hashlib.sha1(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file()}


def test_public_static_is_an_exact_copy_of_app_static():
    # Vercel serves public/static from its file network; if it drifts from
    # app/static, production shows old pictures or styles. Fix: run
    # venv/Scripts/python tools/sync_static.py
    assert _tree(ROOT / "public" / "static") == _tree(ROOT / "app" / "static")


def test_vercel_entry_point_exposes_a_flask_app():
    import importlib.util
    spec = importlib.util.spec_from_file_location("vercel_index", ROOT / "index.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.app.name == "app" and "/teacher/login" in {r.rule for r in mod.app.url_map.iter_rules()}


def test_live_site_refuses_placeholder_secrets(monkeypatch):
    from app import create_app
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("TEACHER_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()
    monkeypatch.setenv("SECRET_KEY", "a-real-long-random-secret-value")
    with pytest.raises(RuntimeError, match="TEACHER_PASSWORD"):
        create_app()
    monkeypatch.setenv("TEACHER_PASSWORD", "a-real-teacher-password")
    assert create_app() is not None


def test_an_empty_production_database_gets_its_tables_on_first_use(monkeypatch, tmp_path):
    # A fresh Neon project has no tables and Vercel has no pre-deploy step, so
    # the first request creates them. (SQLite stands in for Postgres here.)
    import sqlalchemy as sa
    from app import create_app
    db_file = tmp_path / "fresh.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("SECRET_KEY", "a-real-long-random-secret-value")
    monkeypatch.setenv("TEACHER_PASSWORD", "a-real-teacher-password")
    app = create_app()
    assert not db_file.exists() or "worlds" not in sa.inspect(sa.create_engine(f"sqlite:///{db_file.as_posix()}")).get_table_names()
    client = app.test_client()
    assert client.get("/login").status_code == 200
    assert "worlds" in sa.inspect(sa.create_engine(f"sqlite:///{db_file.as_posix()}")).get_table_names()
