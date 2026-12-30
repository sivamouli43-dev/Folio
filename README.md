# Folio student website

Run from the extracted project folder with Python 3.12.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest
.venv/bin/flask run --port 8000
```

Open http://localhost:8000. On Windows use .venv\Scripts\python.exe and .venv\Scripts\pip.exe and run Flask with python -m flask using the virtual environment.

app.py creates catalog.sqlite on first import and seeds seven example titles with illustrative copy statuses. The Flask API sums available copies per ISBN. static/index.html, style.css and app.js provide the responsive dashboard. Covers come from Open Library by ISBN. Icons use Lucide. art.svg is the dashboard illustration.

Try pasting these lines or upload a text-based syllabus. File input takes precedence.

    Unit I: Sorting and Data Structures
    Unit II: Neural Networks

The matcher checks topic words within each numbered unit and expands a few abbreviations. Results stay in memory until refresh. Searches and bookmarks persist in browser storage. Use sample documents only. This local demo uses a fixed student profile and lacks production access controls, isolated document processing, OCR, semantic ranking and live circulation data.

Next steps include authenticated roles, admin catalog import, normalized topic and chapter tables, indexed search and semantic ranking. The separate application can reuse the backend after authentication is added.
