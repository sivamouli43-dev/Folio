# Folio student website

Run from the extracted project folder with Python 3.12.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest
.venv/bin/flask run --port 3000
```

Open http://localhost:3000. On Windows use .venv\Scripts\python.exe and .venv\Scripts\pip.exe and run Flask with python -m flask using the virtual environment.

app.py creates catalog.sqlite on first import and seeds seven example titles with illustrative copy statuses. The Flask API sums available copies per ISBN. static/index.html, style.css and app.js provide the responsive dashboard. Covers come from Open Library by ISBN. Icons use Lucide. art.svg is the dashboard illustration.

Try pasting these lines or upload a text-based syllabus. File input takes precedence.

    Unit I: Sorting and Data Structures
    Unit II: Neural Networks

The matcher checks topic words within each numbered unit and expands a few abbreviations. Results stay in memory until refresh. Searches and bookmarks persist in browser storage. Use sample documents only. The preview uses self-reported student IDs. College verification, login throttling, isolated document processing, OCR, semantic ranking and live circulation data remain future work.

Next steps include admin catalog import, normalized topic and chapter tables, indexed search and semantic ranking. The separate application can reuse the backend after authentication is added.

## Accounts

Students can register at /register. Provision staff from the project directory. Each command prompts for a password.

```sh
.venv/bin/flask create-user faculty FC101 "Maya Rao" "Computer Science"
.venv/bin/flask create-user admin AD101 "Sam Patel" "Library"
```

Select the matching role at login. Click the profile icon to sign out. Sessions expire after eight hours or when the single-server preview restarts. Saved titles and search history are grouped by ID in browser storage and accessible to anyone with access to that browser's storage. Use sample data.
