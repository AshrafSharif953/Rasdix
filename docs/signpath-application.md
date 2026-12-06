# SignPath Foundation — application draft

Status: **draft, not submitted.** Submitting needs Ashraf's approval, because the application represents his project and his account.

Application page: https://signpath.org/apply.html · Conditions: https://signpath.org/terms.html

## What the application is for

A free code-signing certificate for the Waznoun Windows build, issued to SignPath Foundation with the private key held in their HSM, so that `Waznoun-Setup-<version>.exe` no longer trips SmartScreen. Nothing else about the build changes.

## Project description (to paste into the form)

> Waznoun is a free, offline-first business-analytics desktop application for small businesses. A shop or a small company exports its sales from whatever system it already uses (Excel or CSV), and Waznoun cleans the file, finds what is wrong with it, and answers the questions an owner actually asks: what did I sell, what did I earn after cost, which products lose money, which customers stopped buying, why revenue moved, and what is next month likely to look like. It produces an Arabic or English PDF/Excel report that can be handed to someone else.
>
> The application runs entirely on the user's own machine. There is no cloud account, no telemetry beyond two anonymous counters - one per device, sent once, and one per report the user builds - which carry only the version and can be switched off, and no paid API. Data never leaves the device unless the user deliberately configures a read-only online source (Google Sheets, SQL, Shopify) or uses the optional hosted trial.
>
> Written in Python with Streamlit, packaged for Windows with PyInstaller, built from source on GitHub Actions on every push to `main`. Interface in Arabic, English, French, Spanish and Turkish.

## Links

- Repository: https://github.com/AshrafSharif953/Waznoun
- Licence: https://github.com/AshrafSharif953/Waznoun/blob/main/LICENSE (MIT)
- Releases: https://github.com/AshrafSharif953/Waznoun/releases
- Build workflow: https://github.com/AshrafSharif953/Waznoun/blob/main/.github/workflows/build-windows.yml
- Documentation: https://github.com/AshrafSharif953/Waznoun/blob/main/README.md (English and Arabic), `docs/USER_GUIDE.en.md`, `docs/USER_GUIDE.ar.md`, `docs/ARCHITECTURE.md`
- Landing page: https://ashrafsharif953.github.io/Waznoun/
- Optional hosted trial: https://rasdix-app.onrender.com/

## How each condition is met

| Condition | Evidence in the repository |
| --- | --- |
| OSI-approved licence, no dual licensing | MIT in `LICENSE`; nothing in the repository is offered under another licence |
| No proprietary or closed components | All application code is in `waznoun/` and `app.py`; dependencies are permissively licensed (Streamlit, pandas, numpy, reportlab, openpyxl) |
| No malware, no potentially unwanted programs | No auto-update, no bundled installers, no adware. The only outbound requests the app makes on its own are the two anonymous counters documented in the README (one per device, one per report), which can be disabled with `WAZNOUN_COUNTER=off` |
| Actively maintained, with released versions | Public releases since v0.1; the version history is in the releases page and the repository log |
| Documented functionality | README in two languages, user guides in both, architecture document, sample report and screenshots |
| Verifiable automated builds from source | `.github/workflows/build-windows.yml` runs on `windows-latest`, runs the test suite and the page smoke test, builds the exe and zip from the tagged commit, and attaches them to a draft release; the maintainer is the only one who publishes a draft |
| MFA on GitHub and SignPath accounts | GitHub: to be confirmed by Ashraf before applying. SignPath: to be enabled when the account is created |

## Code signing policy (the short version, for the form)

- What gets signed: `Waznoun-Setup-<version>.exe` and `Waznoun-windows-<version>.zip`, built by the GitHub Actions workflow from the commit being released.
- Who approves: Ashraf Sharif, the project maintainer, approves each release by hand after the build and the tests pass.
- What is never signed: local or experimental builds, builds from forks, anything not produced by the workflow above.
- Where the release notes live: the GitHub release body, which states what changed and what is still untested.

## What Ashraf has to do

1. Approve the submission in writing (this draft is not submitted).
2. Enable MFA on the GitHub account `AshrafSharif953`.
3. Create the SignPath account and enable MFA there.
4. Accept the SignPath Foundation code of conduct and terms on submission.

## Honest notes

- Acceptance is discretionary; nothing here guarantees approval.
- Signing does not make SmartScreen trust the file on the first download of a new version immediately; reputation builds over downloads. It does replace "unknown publisher" with a verified publisher.
- Until then the README and the landing page tell the user what the SmartScreen box means and the two clicks that get past it.
