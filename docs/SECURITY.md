# Security notes

Written for the person who has to decide whether this is safe to put on a company laptop. It says
what is protected, what is not, and what has not been tested. Nothing here is a certification.

## What the app does with your data

- Your sales file is read on the machine it runs on. The Windows build makes no network call to
  analyse it: no account, no upload, no telemetry.
- The online copy (`rasdix-app.onrender.com`) is a different thing: there the file goes to the
  server that runs the page, is held for the session, and is not written to disk. The app says this
  on the page itself, in the banner at the top.
- Database connections, when you use them, are made from your machine to your server. Passwords go
  to the operating system keychain through `keyring`, never into the project file or a log.

## The saved project on disk

Saving keeps your work between sessions, in your own data folder (`%LOCALAPPDATA%\Waznoun` on
Windows). That file is **sealed**, not a bare pickle:

- AES-256-GCM, a fresh random nonce per save, and a key derived with scrypt where a passphrase is used.
- **By default** the key is a random machine key kept in the same folder, readable only by your
  account (`0600`). A copy of the project file taken on its own — pasted into a chat, put on a USB
  stick, included in a backup someone else receives — does not open. Someone who can already read
  your files can also read the key, so this is not protection against them.
- **With a passphrase you choose**, the key is derived from it and is never stored. Nothing on the
  machine opens the file without it. If the passphrase is lost the saved project cannot be
  recovered; the app says this before it is set. The original file you imported is never modified,
  so the data is not lost with it.
- Older projects saved by earlier versions, unsealed, still open. They are re-saved sealed the next
  time the work is saved.

## What is not protected

- **The file while it is open.** Anything that can read your screen or your process memory sees it.
- **The machine.** If someone has your unlocked account, they have the data. Encryption at rest does
  not change that.
- **Backups you export** (`Settings → backup`). Those are zip files in the clear; they are yours to
  keep somewhere safe.
- **The online copy.** It runs on someone else's server. Use the Windows build for real data.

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
