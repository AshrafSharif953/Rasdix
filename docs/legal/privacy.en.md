# Privacy policy — Waznoun

Last updated: 5 December 2026

## In short

On the Windows build, nothing leaves your machine and nobody receives your data. The only things the app sends on its own are two anonymous counters: one request the first time this copy runs, which counts the device, and one each time you build a report. Both carry the app version and nothing else, and both can be switched off. On the online trial, the file you upload goes to the server so it can be analysed, stays for the session only, and is not kept, sold or shared. We run no tracking and no ads.

## 1. The Windows build (on your machine)

- It runs offline. There is no call to any server of ours, because there is no server of ours.
- Saved work (the project, accounts, change log, saved sources, dashboards) lives in your user data folder: `%LOCALAPPDATA%\Waznoun` on Windows. You can delete it from File Explorer at any time, or move it with the `WAZNOUN_DATA` variable.
- No tracking, no analytics, no account. Two anonymous counters count devices and reports: one request the first time this copy runs, and one per report you build. Each carries only the app version, the anonymous hash that recognises the device stays on your machine, and both can be switched off with `WAZNOUN_COUNTER=off`.
- The optional AI model is off by default. If you turn it on and enter your own key, it sends the provider you chose a summary of numbers (revenue, margin, row counts), never your rows. You can switch it off at any time.

## 2. The online version (the trial)

- The file you upload is sent to the server running the page so it can be analysed. It is held in the session's memory only; the app does not write it to disk.
- The session ends when you close the page or leave it idle, and the file goes with it.
- The hosting company running the page (Streamlit Community Cloud or Render) may record technical logs such as IP address, browser type and visit time. That is what any website does; we neither control nor read those logs.
- The page uses technical cookies so the session works, as any web app does. There are no advertising or tracking cookies from us.
- There are no accounts or sign-ins on the online version, so we hold no name or email for you.
- If your work is sensitive, use the Windows build. This one is for trying it out.

## 3. We do not sell or share

No selling of data, no sharing with advertisers, no broker. We have no customer database to begin with.

## 4. How long it is kept

- Online: the file is gone when the session ends. We keep no copy.
- Windows: the data stays on your machine until you delete it. We hold no copy.

## 5. Your rights

Since we do not store your data, there is nothing to ask us to delete. What is on your machine, you delete. If you upload a file containing customer data, making sure that is allowed where you live is your responsibility.

## 6. Security

The app writes its files with permissions restricted to your user. Anyone with access to your machine or your data folder can read them. Backups you download from Settings are ordinary files: keep them somewhere safe.

## 7. Children

The program is for shops and businesses, not aimed at children.

## 8. Changes

If this policy changes, the change is written in this same file in the repository and the date above is updated.

## 9. Contact

Any privacy question: open an issue in the repository on GitHub: https://github.com/AshrafSharif953/Waznoun
