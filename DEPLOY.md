# Deploy Folio on Render

This guide runs the Flask website and local AI model as one web service. It needs no separate database server, paid AI key or GitHub Pages setup.

## Before you begin

- The Blueprint selects a **paid Standard web service** for AI memory headroom and a **1 GB persistent disk** for SQLite. Review the current monthly estimate before you apply. Render's free service cannot attach this disk.
- Use a new Blueprint for the initial deployment. A fresh disk starts with 5,000 catalog titles, 15,007 sample copies and one admin. The development database, users, loans and passwords are excluded from Git.
- The onrender.com address will be public even though the GitHub repository is private. Use demonstration data. Student registration uses self-reported IDs. Add institutional identity checks, rate limiting and an upload security review before using real student data.

## Create the service

1. Sign in at [Render](https://dashboard.render.com/) and select the workspace that will own the service.
2. Choose **New → Blueprint**. Connect GitHub when prompted. Give the Render GitHub app access to **sivamouli43-dev/folio**. If the repo is missing, edit the GitHub app's repository selection and refresh Render.
3. Select **folio**, branch **main**. Leave the Blueprint path at **render.yaml** in the repository root. Give the Blueprint a name such as **folio-library**.
4. Fill in **FOLIO_ADMIN_PASSWORD** with a unique password of at least 12 characters. Store it in your password manager. The admin ID is **mprasad**. Do not reuse the development password. Render generates **SECRET_KEY** automatically.
5. Review the paid service and disk. Confirm the disk mount is **/var/data**. Select **Apply** (or **Deploy Blueprint**). No manual build or start command is needed.
6. Open the web service under the Blueprint and watch **Events** and **Logs**. Once the status is **Live**, use the actual onrender.com link on the service page. The first build downloads Python dependencies. The AI model and index are already in Git.
7. Append **/healthz** to the URL. Expect HTTP 200 and `{"status":"ok"}`. On the main page select **Admin** and log in as **mprasad** with the password from step 4. Open Reports and verify the starting inventory.
8. Sign out, register a sample student, then open **Upload syllabus → Try a sample syllabus**. Check each unit. After a later restart, sign back in with the same test account to verify persistence.

## Operating notes

- Keep one instance. The disk is mounted only at runtime, so catalog initialization runs on startup. Disk-backed services have brief downtime during redeploys. The disk is persistent storage, not a separate backup. Take a consistent SQLite backup before migrations. Never commit it.
- The Blueprint runs Gunicorn with one worker and two threads on Render's assigned port. Python is pinned in render.yaml. Keep **FOLIO_PRODUCTION=1**, **FOLIO_DATA_DIR=/var/data** and the generated **SECRET_KEY** stable. Changing the key signs everyone out.
- To rotate the admin password, change **FOLIO_ADMIN_PASSWORD** under **Environment** and redeploy. The app updates the stored hash and invalidates old admin sessions at startup.
- If a build fails, read the first error in **Logs**. For startup configuration errors check password length, secret key and disk path. For memory errors review **Metrics** and instance size. If data disappears, verify the attached disk and mount path before making further changes.
- After setup, pushes to **main** normally trigger a deploy. Check the service's Auto-Deploy setting. Keep secrets in Render, never in the repository.

## Local deployment check

On Linux or macOS, activate a fresh Python 3.12 environment in the repository root, install requirements and run the checks below. The Gunicorn check uses a disposable directory and temporary passwords.

```sh
python -m pip install -r requirements.txt
python -m unittest
python check_deployment.py
```

[Blueprint reference](https://render.com/docs/blueprint-spec) · [Persistent disks](https://render.com/docs/disks) · [Render pricing](https://render.com/pricing)
