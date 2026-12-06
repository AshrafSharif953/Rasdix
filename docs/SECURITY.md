# Security notes

Written for the person who has to decide whether this is safe to put on a company laptop. It says
what is protected, what is not, and what has not been tested. Nothing here is a certification.

## What the app does with your data

- Your sales file is read on the machine it runs on. The Windows build makes no network call to
  analyse it: no account, no upload, no tracking. The one thing it sends on its own is two anonymous
  counters (once per device, and once per report built), carrying only the app version; both can be
  switched off with `WAZNOUN_COUNTER=off`. See the privacy policy for the exact wording.
- The online trial is a different thing: there the file goes to the server that runs the page and is
  held for the session. Its address still carries the product's old name (`rasdix-app.onrender.com`).
  We state that the app does not write the file to disk; that is a claim about a server you cannot
  inspect, so use the Windows build for anything sensitive. The page says this in its top banner.
- The program is closed source, so the design described here (encryption, keychain use, no network
  call for analysis) cannot be read by users. That is why this page also lists what has not been tested.
- Database connections, when you use them, are made from your machine to your server. Passwords go
  to the operating system keychain through `keyring`, never into the project file or a log.

## The saved project on disk

Saving keeps your work between sessions, in your own data folder (`%LOCALAPPDATA%\Waznoun` on
Windows). That file is **sealed**, not a bare pickle:

- AES-256-GCM, a fresh random nonce per save, and a key derived with scrypt where a passphrase is used.
- **By default** the key is a random machine key kept in the same folder, protected by the folder
  permissions of your Windows account (the app also sets file mode `0600`, which does little on Windows). A copy of the project file taken on its own — pasted into a chat, put on a USB
  stick, included in a backup someone else receives — does not open. Someone who can already read
  your files can also read the key, so this is not protection against them.
- **With a passphrase you choose**, the key is derived from it and is never stored. Nothing on the
  machine opens the file without it. If the passphrase is lost the saved project cannot be
  recovered; the app says this before it is set. The original file you imported is never modified,
  so the data is not lost with it.
- Older projects saved by earlier versions, unsealed, still open. They are re-saved sealed the next
  time the work is saved. Inside the seal the project is still a Python pickle, so since 0.70.1 it is
  opened with an allow-list: only table, number and date types load, and a file that asks to run a
  command or call any other function is refused. A project or backup sent by someone else is
  therefore not run. Because the key sits next to the file, whoever can write to that folder can also
  forge a sealed file, and the allow-list is what limits what such a file can do.

## What is not protected

- **The file while it is open.** Anything that can read your screen or your process memory sees it.
- **The machine.** If someone has your unlocked account, they have the data. Encryption at rest does
  not change that.
- **Backups you export** (`Settings → backup`). Those are zip files in the clear; they are yours to
  keep somewhere safe.
- **The online copy.** It runs on someone else's server. Use the Windows build for real data.

## What ships in the installer

Checked by opening the published 0.69.6 zip and listing it, not by assuming:

- The analysis code (`waznoun/*`) is not in the folder as `.py` or `.pyc` files: it is compiled
  into the executable's archive.
- `app.py`, the page code, **is** in the folder as a readable 150 KB file, because Streamlit runs it
  as a script. That is a real limit of the packaging, and it is stated here rather than implied
  otherwise.
- The rest of the `.py` files in `_internal` belong to third-party packages (Streamlit, Altair,
  pandas and so on), which ship their own sources as they always do.
- No obfuscation is applied. Bytecode can be decompiled by anyone who decides to; this packaging
  slows a casual reader and stops nobody determined. Obfuscators that claim more are paid, and the
  free ones mostly move the problem.

## Known dependency findings

Run with `pip-audit -r requirements.txt` against the shipped requirements:

- **Pillow 12.3.0 carries 42 published advisories**, all fixed in 13.0.0. Streamlit 1.68 pins
  `pillow<13`, so upgrading means leaving the tested Streamlit version. The app's own code never
  opens an image (`Image.open` appears nowhere in `waznoun/`), so the image-decoding advisories are
  not reachable through anything a user can load into it. Pillow still ships in the bundle, because
  Streamlit depends on it. This is a known, unfixed risk, not an unknown one.
- No other package in the requirements reported an advisory at the time of writing.

## Untested, and said plainly

- No independent penetration test, no security audit, and no certification (SOC 2, ISO 27001) of
  any kind.
- The Windows installer is **not code signed**. Windows SmartScreen will warn on first run. Signing
  needs a paid certificate; until then the honest statement is that the warning is expected.
- Antivirus behaviour is not verified across engines.
- No multi-user access control beyond the local accounts in the app, which separate saved projects
  between users on one machine but are not a hardened authentication system.
- No fuzzing of the file parsers.

## Reporting a problem

Open an issue at https://github.com/AshrafSharif953/Waznoun/issues with what you did and what
happened. Please do not attach a real company file; a small made-up file that shows the problem is
enough.
