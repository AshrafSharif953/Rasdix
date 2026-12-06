# Running Waznoun online (trial)

The Windows build is the product: it keeps every file on the user's own machine and works offline.
The online trial exists so someone can try Waznoun before installing anything. It is a demo, and the app says so
on every page: whatever is uploaded goes to the server that runs the page, for that session only, and nothing is
stored after it.

## What the deployment needs

- This repository, public. Entry point: `app.py`.
- `requirements.txt`: version ranges tested on Windows with pandas 3.1, Streamlit 1.68, and locally with
  Streamlit 1.65. Do not loosen the upper bounds without running the test suite.
- `.streamlit/config.toml`: 25 MB upload limit, headless, no usage stats, the app's theme.
- One secret: `WAZNOUN_MODE = "web"`. That single switch does all of this:
  - the trial warning appears at the top of every page, and on the privacy page;
  - there is no sign-in, no saved project, no audit log, no sources page (all of those are local-only);
  - nothing is written to the server's disk.

## Streamlit Community Cloud (free, recommended)

1. Sign in at <https://share.streamlit.io> with the GitHub account that owns the repo.
2. **New app**: repository `AshrafSharif953/Waznoun`, branch `main`, main file `app.py`.
3. **Advanced settings**: Python 3.12 (3.11 also works). In **Secrets** paste:

   ```toml
   WAZNOUN_MODE = "web"
   ```

4. Deploy. The first build installs the requirements in 2 to 4 minutes.
5. Check the deployment:
   - the warning banner is visible on the home page;
   - "Try the demo data" loads and the overview shows numbers;
   - Data Cleaning shows automatic cleaning and the outliers table;
   - Settings shows no saved project, and the sources page is gone from the sidebar;
   - switching language to English keeps the banner.
6. The free app sleeps after about 12 hours without visitors; the next visit takes around 30 seconds to wake.

Limits that matter: 1 GB RAM per app, and the filesystem is ephemeral. Both are fine here because the trial
never stores anything.

## Hugging Face Spaces (alternative)

1. Create a Space, SDK **Streamlit**, blank template.
2. Push this repository into the Space (or connect GitHub in the Space settings).
3. Space settings, **Variables and secrets**: add a secret `WAZNOUN_MODE` with the value `web`.
4. The Space installs `requirements.txt` and runs `app.py` by default.
5. Free CPU Spaces sleep after 48 hours of inactivity.

## Checking it locally before publishing

```bash
pip install -r requirements.txt
WAZNOUN_MODE=web streamlit run app.py      # Windows PowerShell: $env:WAZNOUN_MODE="web"; streamlit run app.py
```

Then open <http://localhost:8501> and walk the pages: home, demo data, cleaning, exports, settings.

Without `WAZNOUN_MODE` the same code runs as the offline app: sign-in, saved projects, sources, no banner.

## What the trial does not do

- No accounts, no audit log, no saved projects: the server keeps nothing between visits.
- No scheduled refresh and no local file sources; the Windows version owns those.
- Uploads are capped at 25 MB by the server configuration.

## Status

Not published yet. Publishing needs Ashraf's go-ahead first.
