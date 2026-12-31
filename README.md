# Folio college library

[Deploy free on Hugging Face Spaces with Neon PostgreSQL](SPACES.md) using the Windows upload helper.

[Deploy on Render](DEPLOY.md) with the included Blueprint. The persistent SQLite setup requires a paid Render service and disk.

## Local setup

Run from the extracted project folder with Python 3.12.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest
.venv/bin/flask run --port 3000
```

Open http://localhost:3000. On Windows use .venv\Scripts\python.exe and .venv\Scripts\pip.exe and run Flask with python -m flask using the virtual environment.

app.py creates catalog.sqlite on first import with 5,000 titles. Seven example titles have illustrative copy statuses. The Flask API sums available copies per ISBN. templates/dashboard.html, style.css and app.js provide the responsive dashboard. Covers come from Open Library by ISBN. Icons use Lucide. art.svg is the dashboard illustration.

Try pasting these lines or upload a text-based syllabus. File input takes precedence.

    Unit I: Sorting and Data Structures
    Unit II: Neural Networks

The matcher uses local MiniLM embeddings, topic phrases and selected chapter references. Results stay in memory until refresh. Searches and bookmarks persist in browser storage. Use sample documents only. The preview uses self-reported student and faculty IDs. College verification, login throttling, isolated document processing, OCR, institutional identity integration remain future work.



## Accounts

Students and faculty can register at /register. Provision additional accounts from the project directory. Each command prompts for a password.

```sh
.venv/bin/flask create-user faculty FC101 "Maya Rao" "Computer Science"
.venv/bin/flask create-user admin mprasad "M Prasad" "CSE"
```

Select the matching role at login. Click the profile icon to sign out. Sessions expire after eight hours or when the single-server preview restarts. Saved titles and search history are grouped by ID in browser storage and accessible to anyone with access to that browser's storage. Use sample data.

## Manage books

Sign in as an admin and select Manage books. The pencil edits metadata and the trash button asks for confirmation before deleting a title and all copies. Copies lets you add available copies, mark a copy issued or returned, and remove available copies. New loans require a registered borrower and a due date. Changing an ISBN leaves existing browser bookmarks under the original ISBN.

Import UTF-8 CSV or Excel .xlsx files using the headers in static/books.csv. The sample row is a real importable example. Replace it with your data. Format ISBN cells as text. Use the first worksheet, up to 10,000 titles and 100,000 copies per batch, 1–500 copies per new title. Copies above the available count start as issued. All fields are required. Existing ISBNs are rejected. An invalid row rolls back the batch.

## Circulation

Admin → Circulation → Issue book assigns a copy to a registered student or faculty member. The default due date is 14 days ahead. A loan becomes overdue on the day after its due date, using the server calendar. Return the book from Circulation or Manage books → Copies. The History tab preserves returned loans even if the title is later removed. Active loans block title deletion and ISBN changes. Members see only their own records under My loans.

Pre-existing or imported issued copies without borrowers are unassigned. Return them through Manage books → Copies. They are excluded from overdue counts.

New local databases have no built-in password. Create your local admin with the command above. Render uses the password you set during deployment for mprasad. Faculty applications require admin review. Administrators should verify affiliation before approval.

## Syllabus recommendations

Sign in as student or faculty and choose Upload syllabus → Try a sample syllabus. The parser recognizes numbered units, modules and chapters. Limit each request to 60 units and 300 topic phrases. The local English model in model/ is the quantized ONNX version of sentence-transformers/all-MiniLM-L6-v2 distributed by https://huggingface.co/Xenova/all-MiniLM-L6-v2 under Apache 2.0. The tokenizer and model are bundled for offline inference. Catalog vectors are cached in server memory.

semantic.py combines normalized vector similarity with exact phrase matches. Estimated relevance weights average best topic similarity across the unit at 65%, the strongest match at 25% and presence of a linked chapter at 10%. Weak similarities below 0.48 contribute zero to the average. The top ten titles clearing the 0.52 best-match threshold are shown. This score does not estimate probability of exam coverage. chapters.py maps selected topics for the seven original ISBNs. The remaining titles use cataloged contents as described below.

## Expanded catalog

The included catalog.json contains 4,993 distinct ISBN-13 records from the [Library of Congress 2016 MARC distribution](https://archive.org/details/marc_loc_2016), BooksAll parts 40–42. Records store ISBN, title, primary creator or responsibility statement, publisher, publication year, subjects, selected contents, LCCN and call number. The catalog links to each source record. MARC fields 020, 245, 100/110, 260/264, 008, 650, 505, 001 and 050 supply those values. ISBN-10 values were converted to ISBN-13. Subjects are topic labels. Contents are selected headings, which may include sections or essays. They are not complete chapter lists. Titles are predominantly English-language computing, math, engineering, business and economics books from a historical snapshot, not a comprehensive current college collection.

collection_data.py loads the new titles once. A one-time migration adds three available sample copies to each title without holdings. Existing inventory is preserved. Admins can add holdings with Manage books → Copies. Changing an ISBN breaks the link to edition-specific metadata. The catalog-index.npz file holds quantized embeddings for titles, topics and headings. Run python build_index.py from this directory to regenerate it after changing catalog.json. No uploads are saved in the index.

## Faculty approvals and filters

Students register immediately. Faculty requests are stored separately with a password hash. Admin dashboard and Members show pending requests, refreshed every 60 seconds while visible. Approval creates the account and removes the request in one transaction. Declining removes the request and allows reapplication. Existing accounts are unchanged.

Browse books and Manage books combine keyword search with partial subject and author matches, category and availability. Categories use Library of Congress classification prefixes for the expanded catalog, Computer science for the seven starter titles and the subject for additional manual entries. An available title has at least one available copy. The initial 15,007 copies are demonstration inventory only.

## Member management and reporting

Admins can open Members to search student and faculty records, filter by role and status, view borrowing totals, edit names and departments, and block or unblock accounts. IDs and roles stay fixed. Blocking invalidates prior sessions on their next request and prevents new loans. Return outstanding loans before deleting an account. Deleted borrowers' past loans remain in aggregate reports without their ID or name. A reused ID gets a separate browser storage namespace. Browser-local history and bookmarks are not remotely erased.

Reports summarizes titles by category, inventory, membership, and six calendar months of recorded issues and returns. The snapshot uses server dates. PDF and Excel downloads are generated from the same statistics. The 15 unassigned starter copies are included in inventory totals and excluded from monthly activity.

## PostgreSQL regression tests

On Linux with Python 3.12, install `requirements-space.txt`. Run `python check_postgres.py` with a disposable local PostgreSQL server listening on 127.0.0.1, port 55432 (override with `PGPORT`). Set `PGPASSWORD` for the local postgres role, which must be able to create databases. Tests create and remove randomly named databases and exercise the WebSocket bridge using a local endpoint. This test never needs Neon credentials.
