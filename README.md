# Arsenal inventory system

Tracks every item by serial number: who holds it, since when, stock per type, and the full
take/return history. People identify themselves at a kiosk by face, then scan the item's QR label.

Everything runs on **one PC** by default. The API and web UI only accept connections from that PC,
so there is no login. Reference photos are stored in the project-root `photos/` folder.

## Quick start

**You need:** Docker Desktop (running) and Python 3.9+ from python.org. Nothing else.

- **Windows:** double-click **`INSTALL_AND_RUN.bat`**.
- **Linux / macOS:** `bash install_and_run.sh` (read the top of that file for the 2 system packages the camera app needs).

The first run creates passwords, builds everything and installs the kiosk app. It downloads about
3 GB and takes 10-20 minutes, so it needs internet. Then it opens the web UI (http://localhost:8080)
and the kiosk window. After that the system also works offline, face recognition included.

Run the same file again after every restart: it only starts things, which takes about a minute.
Your data and passwords are always kept. **`STOP.bat`** (or `bash stop.sh`) stops everything.

## What's in this folder

| Part | Folder / file | What it is |
|---|---|---|
| Start / stop | `INSTALL_AND_RUN.bat`, `STOP.bat` (`.sh` for Linux/macOS) | One-click install + run, and stop |
| Backend | `main.py`, `docker-compose.yml`, `dockerfile` | API and PostgreSQL database, run by Docker |
| Reference photos | `photos/` (created automatically) | Local photo files served through expiring API links |
| Web UI | `stock-keeper-ui-main/` | Manage types, items, users; take/return; print QR labels. Runs in Docker. |
| Kiosk app | `Arsenal-desrilize-qr/qr_scanner_gui.py` | Camera app: recognises the face, then scans the item QR |
| Backup | `backup.bat`, `restore.bat` | Save and restore all data and photos |
| Settings | `.env` (made on the first run) | Passwords and options for this installation; keep it private |
| Tests | `tests/smoke_test.py` | End-to-end check of a running system |

## Daily use

- Web UI: http://localhost:8080 · API docs: http://localhost:8000/docs
- The kiosk window opens with `INSTALL_AND_RUN.bat`. If no camera is connected it says so and keeps
  checking every 5 seconds, so you can plug one in at any time.

### Setting up equipment and people (web UI)

1. **Add Type** for each kind of equipment (Rifle, Pistol, ...).
2. **Add Item** for each physical item: its serial number and type.
3. On the **Items** tab, tick items and click **Print labels**. Stick each QR label on its item.
4. **Add User** with a clear, front-facing **face photo**. The Users tab shows "Registered" when the
   kiosk can recognise them. Use the pencil icon to change a name or photo.

### At the kiosk

1. The person stands in front of the camera until their name appears.
2. They show the item's QR label within 30 seconds.
3. The kiosk decides: if they hold that item it is **returned**, otherwise it is **taken**.
   For a checkout, choose a **6-hour** or **12-hour** period. Returns take effect immediately.

If the kiosk says a scan was unconfirmed, identify yourself and scan the same item again.
The kiosk saves the original scan ID in its local application-data folder before sending
the request. It reuses that ID after a kiosk restart under the same OS account and API URL.
API clients calling `POST /scan` must send a UUID in `scan_id` and reuse it for retries.

Take and return also work from the web UI (buttons above the tables).
The **Items** tab shows when each checkout is due, how long the item has been out, and an
**Overdue** flag once its return deadline passes. The item stays checked out until it is returned.

### Rules the system enforces

- An item can only be taken if it is in the armory, and only returned if it is checked out.
- Someone else can return an item for its holder; the history notes "returned on behalf of ...".
- A face can belong to only one user. A photo with no face is refused.
- Items, types and users that have history are never deleted (the history must stay complete).

## Kiosk app

`INSTALL_AND_RUN.bat` installs it in its own Python environment (`.kiosk-venv`) and starts it.

Optional, for a PC without Python: `Arsenal-desrilize-qr\build_exe.bat` builds a standalone
`Arsenal-desrilize-qr\dist\ArsenalKiosk\ArsenalKiosk.exe`. Copy the whole `ArsenalKiosk` folder.

Settings are in `kiosk.env` next to the script or the .exe:
`API_URL` (default `http://localhost:8000`) and `CAMERA_INDEX` (try `1` if the wrong camera opens).

## Backup and restore

- **`backup.bat`** saves the database and all photos to `backups\` (for example
  `db-20261216-000750.sql` and `photos-20261216-000750.tar.gz`). Copy that folder to another disk regularly.
- **`restore.bat 20261216-000750`** uses both files from the same backup. It **replaces** all current data and asks you to type YES.

### Upgrading from MinIO photo storage

If the old instance has photos, export its `user-images` bucket into `photos/` before starting the
updated stack. Preserve the object paths so each photo lands at `photos/users/YYYYMMDD/<id>.jpg`.
With the MinIO Client configured for the old instance under an alias named `old`, run
`mc mirror old/user-images ./photos` from the project root. The database already uses those paths.

For an older `photos-*.tar.gz` backup, restore its photo volume with the previous release first,
then export the bucket. Repack the exported files with `tar -czf <archive> -C photos .` and use the
new archive alongside the original database dump with the same timestamp.

## Moving to another PC

1. Make a backup (`backup.bat`).
2. Copy this folder **without** `.kiosk-venv`, `stock-keeper-ui-main\node_modules`,
   `Arsenal-desrilize-qr\.build-venv`, `Arsenal-desrilize-qr\build` and `Arsenal-desrilize-qr\dist`
   (they are rebuilt on the new PC), plus the `backups` folder.
3. On the new PC run `INSTALL_AND_RUN.bat`, then `restore.bat <timestamp>` to bring the data across.

## Settings (`.env`)

| Setting | Meaning |
|---|---|
| `AUTH_REQUIRED` | `false` (default): no login, this PC only. See below to allow other PCs. |
| `ARSENAL_API_PORT` | Local API port, default `8000`. If you change it, update `API_URL` in `Arsenal-desrilize-qr/kiosk.env` and rerun the launcher to rebuild the web UI. |
| `ARSENAL_UI_PORT` | Local web UI port, default `8080`. |
| `POSTGRES_PASSWORD` | Database password, random per installation |
| `FACE_THRESHOLD` | Face match strictness, default `0.35`; lower is stricter |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SECRET_KEY`, `KIOSK_API_KEY` | Used only when `AUTH_REQUIRED=true` |

After changing `.env`, run `docker compose up -d`.

### If other PCs need access later

1. In `.env` set `AUTH_REQUIRED=true` (the web UI then asks for `ADMIN_USERNAME` / `ADMIN_PASSWORD`,
   and the kiosk needs `KIOSK_API_KEY` in its `kiosk.env`).
2. In `docker-compose.yml` remove `127.0.0.1:` from the API and web UI port mappings.
3. Run `docker compose up -d`. Other PCs open `http://<this PC's address>:8080`.

## Troubleshooting

| Problem | Fix |
|---|---|
| Web UI says it cannot reach the server | Start Docker Desktop, then `INSTALL_AND_RUN.bat`. Check `docker compose ps`. |
| API does not start | `docker compose logs web` |
| Port already in use (8000, 8080 or 5432) | Another program uses it; close it, or change the left-hand port in `docker-compose.yml`. |
| Kiosk window does not open | Run `.kiosk-venv\Scripts\python.exe Arsenal-desrilize-qr\qr_scanner_gui.py` to see the error. |
| Kiosk: "Face not recognised" | Check the user shows "Registered"; try a clearer photo; good front lighting helps. |
| Kiosk: wrong camera | Set `CAMERA_INDEX=1` in `kiosk.env`. |
| Kiosk: "already taken by ..." | That person holds the item; they (or someone on their behalf) must return it first. |

## Checking the system works

With the system running:
`.kiosk-venv\Scripts\python.exe tests\smoke_test.py` runs about 30 checks (stock rules, kiosk scans, deletes, faces).
It creates test records named `smoke-...`, so run it on a test installation, not on live data.

Older notes in `QR_SCANNER_INTEGRATION.md` and `INTEGRATION_COMPLETE.md` describe the previous version.
