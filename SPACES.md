# Deploy Folio on Hugging Face Spaces and Neon

Use the free **CPU Basic** Space and a **Free** Neon project. Both can sleep when idle and have usage limits. Check the plan shown before creating either resource. No GPU, paid disk, AI key, local Docker installation or running laptop is needed after upload.

This is a college demo. Use fictional members and sample syllabi. Student IDs are self-reported. A public Space exposes the uploaded source and app to everyone, even if GitHub is private. Choose a private Space to keep both restricted. Neon stores the live library records. Local SQLite accounts, loans and edits stay on your PC.

## 1. Create the online database

1. Sign in to [Neon](https://console.neon.tech/) and create a **Free** project named **folio**. Choose a region close to the Space, such as AWS US East (N. Virginia) for a US East deployment.
2. Open **Connect**. Select the default database and its owner role. Turn **Connection pooling** off. Choose the plain PostgreSQL connection string.
3. Copy the entire URL beginning with `postgresql://`. Include the password and query string. Omit any `psql` command and surrounding quotes. Keep this private. Use a fresh database dedicated to Folio. No manual SQL import is needed.

## 2. Create the app

1. Sign in to [Hugging Face](https://huggingface.co/new-space). Choose your username as owner, name the Space **folio**, and choose **Docker**, **Blank**, and **CPU Basic (free)**. Choose visibility and create the Space.
2. In Windows PowerShell, generate a random signing key and keep its output private.

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

3. Open the Space **Settings** → **Variables and secrets**. Use **New secret** three times. Paste only the value for each entry, without quotes.

| Secret name | Value |
| --- | --- |
| `DATABASE_URL` | Entire Neon connection string |
| `SECRET_KEY` | The 64 characters generated above |
| `FOLIO_ADMIN_PASSWORD` | A new unique password of at least 12 characters for admin ID `mprasad` |

Do not put these in GitHub, a public variable, screenshots or chat. Changing the password secret and restarting updates the admin account. Changing the signing key ends active sessions.

## 3. Upload from Windows

1. Open [Folio on GitHub](https://github.com/sivamouli43-dev/folio), select **Code** → **Download ZIP**, and extract it into a new folder. Keep your working local folder separate.
2. At [Hugging Face access tokens](https://huggingface.co/settings/tokens), create a **fine-grained** token with read and write access to the specific **your-username/folio** Space. Copy it now.
3. In the extracted folder containing **deploy_space.py**, right-click empty space and choose **Open in Terminal**. Run each command in PowerShell.

```powershell
python -m venv .upload
.\.upload\Scripts\python.exe -m pip install "huggingface_hub==0.36.2"
.\.upload\Scripts\python.exe deploy_space.py
```

4. Enter the Space ID, for example `your-username/folio`. Paste the Hugging Face token and press Enter. The token stays invisible. Verify the destination and visibility before typing **DEPLOY**. The script uploads runtime files, the catalog, AI model, Dockerfile and a Space README. It replaces matching files in that Space. It does not upload your virtual environment, Git history, database or secrets.
5. When the upload finishes, revoke the upload token if you are done. The running app does not need it. For updates, repeat this section with the latest code and the same Space. GitHub pushes alone do not redeploy the app.

## 4. Verify and share

1. Open the Space logs. Wait for **Running**. On first start Folio creates the tables, 5,000 titles, 15,007 sample copies and the administrator.
2. Use the Space menu to **Open in new tab** or copy the direct app URL ending in **.hf.space** from the embed options. Use this direct URL for sign-in and sharing. The embedded preview can be blank because Folio blocks framing and uses secure cookies.
3. Visit `/healthz` on that URL. Expect `{"status":"ok"}`. Return to the home page and sign in as **Admin** with ID **mprasad** and the password you set. Check the Reports totals.
4. Register a test student, issue a book, restart the Space from Settings and check the loan is still there. Return it. A private Space requires authorized Hugging Face access for each viewer.

## Troubleshooting

- **Upload denied** — Check the owner and Space name and the token's repository permissions. Use the Hugging Face token at the hidden prompt.
- **Runtime error** — Check the three secret names and values, Neon project status, and the first error in the Space logs. Copy a fresh direct URL if needed. Restart after corrections. Redact all credentials before sharing logs.
- **Slow first request** — Allow time for sleeping free services to resume. Monitor Neon usage and close idle admin tabs.
- **Storage** — The Space filesystem is temporary. The app fails startup if the Neon URL is missing. The Docker configuration uses TLS WebSockets on port 443 to Neon, with a private local socket for psycopg. The database owner must be able to create the citext extension. Bookmarks and search history remain in each browser.

See [Spaces networking](https://huggingface.co/docs/hub/spaces-overview#networking), [Docker Spaces](https://huggingface.co/docs/hub/spaces-sdks-docker) and [Neon connection details](https://neon.com/docs/connect/connect-from-any-app).
