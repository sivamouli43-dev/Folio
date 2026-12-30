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

The matcher checks topic words within each numbered unit and expands a few abbreviations. Results stay in memory until refresh. Searches and bookmarks persist in browser storage. Use sample documents only. The preview uses self-reported student and faculty IDs. College verification, login throttling, isolated document processing, OCR, semantic ranking and live circulation data remain future work.

Next steps include admin catalog import, normalized topic and chapter tables, indexed search and semantic ranking. The separate application can reuse the backend after authentication is added.

## Accounts

Students and faculty can register at /register. Provision additional accounts from the project directory. Each command prompts for a password.

```sh
.venv/bin/flask create-user faculty FC101 "Maya Rao" "Computer Science"
.venv/bin/flask create-user admin AD101 "Sam Patel" "Library"
```

Select the matching role at login. Click the profile icon to sign out. Sessions expire after eight hours or when the single-server preview restarts. Saved titles and search history are grouped by ID in browser storage and accessible to anyone with access to that browser's storage. Use sample data.

## Manage books

Sign in as an admin and select Manage books. The pencil edits metadata and the trash button asks for confirmation before deleting a title and all copies. Copies lets you add available copies, mark a copy issued or returned, and remove available copies. New loans require a registered borrower and a due date. Changing an ISBN leaves existing browser bookmarks under the original ISBN.

Import UTF-8 CSV or Excel .xlsx files using the headers in static/books.csv. The sample row is a real importable example. Replace it with your data. Format ISBN cells as text. Use the first worksheet, up to 10,000 titles and 100,000 copies per batch, 1–500 copies per new title. Copies above the available count start as issued. All fields are required. Existing ISBNs are rejected. An invalid row rolls back the batch.

## Circulation

Admin → Circulation → Issue book assigns a copy to a registered student or faculty member. The default due date is 14 days ahead. A loan becomes overdue on the day after its due date, using the server calendar. Return the book from Circulation or Manage books → Copies. The History tab preserves returned loans even if the title is later removed. Active loans block title deletion and ISBN changes. Members see only their own records under My loans.

Pre-existing or imported issued copies without borrowers are unassigned. Return them through Manage books → Copies. They are excluded from overdue counts.

This preview seeds the requested mprasad administrator with a password hash. Remove the demo seed and rotate the account password before deployment. Faculty self-registration does not verify institutional affiliation.
