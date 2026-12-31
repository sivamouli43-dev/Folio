"""Upload only Folio runtime files to a dedicated, existing Hugging Face Space."""
from getpass import getpass
from pathlib import Path
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
FILES = """
Dockerfile .dockerignore requirements.txt requirements-space.txt
app.py postgres.py postgres.sql chapters.py collection_data.py reports.py semantic.py
catalog.json catalog-index.npz model/encoder.onnx model/tokenizer.json model/LICENSE
templates/auth.html templates/dashboard.html static/admin.js static/app.js static/art.svg
static/book.svg static/books.csv static/icons.js static/sample-syllabus.txt static/style.css
static/9780131103627.jpg static/9780132350884.jpg static/9780134610993.jpg
static/9780262035613.jpg static/9780262046305.jpg static/9780387310732.jpg
static/9781491957660.jpg
""".split()
CARD = """---
title: Folio
emoji: 📚
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
---

# Folio college library

Use the Space menu to open the app in a new tab for sign-in.
This demo uses sample data. Please use fictional accounts and sample syllabi only.
"""


def stage(folder):
    for name in FILES:
        source = ROOT / name
        if not source.is_file() or source.resolve() != source:
            raise SystemExit(f"Missing or linked file {name}. Extract the full GitHub ZIP first.")
        if source.suffix in ('.npz', '.onnx') and source.stat().st_size < 1_000_000:
            raise SystemExit(f"Download the complete {name} before deploying.")
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (folder / 'README.md').write_text(CARD, encoding='utf-8')


def main():
    from huggingface_hub import HfApi

    space = input("Existing Space ID (username/folio): ").strip()
    if not re.fullmatch(r'[\w-]+/[\w.-]+', space):
        raise SystemExit("Enter the Space ID only, without the website address.")
    with tempfile.TemporaryDirectory() as temp:
        stage(Path(temp))
        token = getpass("Hugging Face write token (hidden): ").strip()
        if not token.startswith("hf_"):
            raise SystemExit("Expected a Hugging Face access token.")
        api = HfApi(endpoint='https://huggingface.co', token=token)
        info = api.space_info(space)
        visibility = "private" if info.private else "PUBLIC (anyone can read the uploaded code)"
        print(f"Destination: {info.id} — {visibility}")
        if input("Replace matching app files and README? Type DEPLOY to continue: ").strip() != "DEPLOY":
            return
        api.upload_folder(repo_id=space, repo_type="space", folder_path=temp,
                          commit_message="Deploy Folio with Neon PostgreSQL")
        print(f"Upload complete. Check build logs at https://huggingface.co/spaces/{space}")


if __name__ == '__main__':
    main()
