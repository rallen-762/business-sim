"""Copy app/static to public/static for Vercel.

Vercel serves anything under public/ from its file network, at the site root,
so public/static/css/style.css answers /static/css/style.css -- the same URL
Flask's url_for('static', ...) already generates. That keeps every picture and
stylesheet out of the (limited, metered) Python function. app/static stays the
source of truth; this makes the copy. tests/test_vercel.py fails if they differ.

Run after changing anything in app/static:   venv/Scripts/python tools/sync_static.py
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "app" / "static"
DST = ROOT / "public" / "static"


def main():
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST)
    n = sum(1 for p in DST.rglob("*") if p.is_file())
    print(f"copied {n} files: {SRC} -> {DST}")


if __name__ == "__main__":
    main()
