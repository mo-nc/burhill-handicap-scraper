## Burhill Handicap Scraper

Script & library to log in to the Burhill members portal and export the handicap list to CSV.

### Features
* Session based login with hidden field capture
* Generic table parsing (auto-normalizes headers)
* CSV export & optional JSON output
* Environment variable / .env based configuration
* Unit tests for core parsing & export logic

### Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Configuration
Copy `.env.example` to `.env` and fill in real credentials:

```bash
cp .env.example .env
echo "BURHILL_USERNAME=me" >> .env
echo "BURHILL_PASSWORD=secret" >> .env
```

Variables:
* `BURHILL_USERNAME`, `BURHILL_PASSWORD`
* `BURHILL_HANDICAP_URL` (override if needed)
* `BURHILL_LOGIN_URL` (root login page)

### Usage

```bash
python -m src.main --output handicaps.csv
```

Options:
* `--username/--password` override env vars
* `--json` also print JSON of rows
* `--debug` re-raise exceptions
* `--gdrive` upload resulting CSV to Google Drive (service account)
* `--gdrive-folder` specify Drive folder ID
* `--gdrive-creds` path to service account JSON (else env GOOGLE_APPLICATION_CREDENTIALS)

Empty rows (all blank columns) are automatically skipped in the CSV.

### Google Drive Upload

Service Account method:
1. Create a Google Cloud project & enable Drive API.
2. Create a service account; generate a JSON key file.
3. Share the destination Drive folder with the service account email if using a non-shared My Drive folder.
4. Set env var:
```bash
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json
```
5. Run with upload:
```bash
python -m src.main --output handicaps.csv --gdrive --gdrive-folder <FOLDER_ID>
```

### Library Usage

```python
from requests import Session
from src.auth.login import login
from src.scraper.handicap_scraper import get_handicaps
from src.exporters.csv_exporter import export_to_csv

with Session() as s:
    login(s, username="user", password="pass")
    rows = get_handicaps(s)
    export_to_csv(rows, "handicaps.csv")
```

### Testing

```bash
pytest -q
```

### Notes & Caveats
* Field names for the login form are guessed (`username`/`password`). Adjust in `src/auth/login.py` if different.
* If additional anti-bot measures exist (CAPTCHA / JS), a headless browser solution would be required.
* Always respect the site's terms of service.

### Automation (macOS 5:00 GMT Daily)

The most reliable way to schedule this on macOS is a `launchd` LaunchAgent. `cron` works but doesn't automatically pick up your login keychain settings and is less integrated. However, if you prefer `cron` see the alternative below.

Because you want 05:00 GMT (UTC) every day, set the `TZ=UTC` environment variable in the job so that local DST changes don't shift the run time.

#### 1. Create / Activate Virtual Environment & Install
```bash
cd /path/to/burhill-handicap-scraper
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

#### 2. Copy and Edit the Provided LaunchAgent

An example plist is in `scripts/com.burhill.handicapscraper.plist`.

Edit the placeholders (`USERNAME`, credentials, Drive folder ID) and ensure the Python path points to your `.venv`.

Key points:
* `StartCalendarInterval` set to Hour=5 Minute=0 (with `TZ=UTC`)
* `EnvironmentVariables` includes credentials and `TZ=UTC`
* Output files go to `~/Library/Logs/`

#### 3. Install the LaunchAgent
```bash
mkdir -p ~/Library/LaunchAgents
cp scripts/com.burhill.handicapscraper.plist ~/Library/LaunchAgents/
sed -i '' "s/USERNAME/$(whoami)/g" ~/Library/LaunchAgents/com.burhill.handicapscraper.plist
launchctl load ~/Library/LaunchAgents/com.burhill.handicapscraper.plist
launchctl start com.burhill.handicapscraper   # optional immediate run
```

To verify:
```bash
launchctl list | grep handicapscraper
tail -f ~/Library/Logs/burhill_handicap_scraper.out
```

#### 4. Updating the Script
After pulling new changes:
```bash
cd /path/to/burhill-handicap-scraper
source .venv/bin/activate
pip install -r requirements.txt --upgrade
```
No need to unload/reload unless you changed the plist itself.

#### 5. Unload / Remove
```bash
launchctl unload ~/Library/LaunchAgents/com.burhill.handicapscraper.plist
rm ~/Library/LaunchAgents/com.burhill.handicapscraper.plist
```

#### Missing Names Reporting
The script prints a block titled `Names not found (no handicap data):` listing any allowed names from `player_names.txt` that weren't present that day. Check the log file for this list.

#### Optional: Upload to Google Drive
Add `--gdrive --gdrive-folder <FOLDER_ID>` into the `ProgramArguments` array in the plist (already indicated by a comment). Ensure the service account JSON path is correct and folder shared if needed.

### Cron Alternative (Not DST Safe Without UTC)
If you still want cron:
1. Ensure your environment variables are available (you may want to source a file).
2. Add this line via `crontab -e` (runs at 05:00 UTC):
```cron
0 5 * * * cd /path/to/burhill-handicap-scraper && TZ=UTC /path/to/burhill-handicap-scraper/.venv/bin/python -m src.main --output handicaps_$(date -u +\%Y\%m\%d).csv >> ~/Library/Logs/burhill_handicap_scraper.out 2>&1
```
If your system timezone isn't UTC, using `TZ=UTC` ensures UTC scheduling; some cron implementations still interpret the fields in local time—`launchd` is preferred for precise UTC scheduling across DST.
