# Mail Monster: Gmail Cleanup Tool

A full-stack Gmail inbox cleanup tool with a Flask web app at its center: it scans
your inbox, ranks the senders sending you the most mail, and walks you through
unsubscribing, archiving, or trashing them, with a guided confirmation step before
anything happens to your mail. A set of command-line tools built on the same core
logic are also included for scripting or terminal use.

## Features

- **Scan and rank**: pulls your inbox via the Gmail API and ranks senders by
  message volume, with unsubscribe method detection (one-click, link, mailto) for
  each one.
- **One-click unsubscribe**: sends the RFC 8058 List-Unsubscribe=One-Click request
  directly to eligible senders, no guessing at unsubscribe links or mailto
  addresses.
- **Archive and trash the existing backlog**: not just future mail. Archive
  removes the inbox label (fully recoverable in All Mail); trash moves messages to
  Gmail Trash (recoverable for about 30 days). Permanent deletion is never used.
- **Eligibility grouping**: senders are split into a "Bulk" group (one-click
  eligible, safe to batch-act on) and an "Other" group (may be personal contacts
  or non-standard mailing lists) which defaults to no action selected, so nothing
  happens to a possible personal contact unless you deliberately opt in.
- **Already-acted-on detection**: rereading the same senders in a later run flags
  ones you've already unsubscribed from or previously archived/trashed, pulled
  from the audit logs, so you don't re-offer or duplicate work.
- **Confirmation preview before anything happens**: an exact preview of what will
  be unsubscribed, archived, and trashed, with live inbox counts, before you
  confirm. Trashing additionally requires typing "TRASH" to confirm.
- **Per-sender error isolation**: one sender's failure (a timeout, a non-2xx
  response, an API error) doesn't abort the run. It's logged and the rest
  continues.
- **Append-only audit trail**: every unsubscribe attempt and every archive/trash
  sweep is logged incrementally, so a run that's interrupted partway is still
  fully recorded.
- **A custom pixel-art character**: an animated "Mail Monster" walks, reacts, and
  peeks around the UI (hand-drawn/animated by the developer, see Credits).
- **Automatic dark mode**: follows your OS light/dark setting, no toggle needed.

## Tech stack

Python, Flask, the Gmail API (`google-api-python-client`), OAuth 2.0
(`google-auth-oauthlib`), Flask-WTF for CSRF protection, and a hand-written
vanilla JS/CSS frontend (no frontend framework or build step).

## Screenshots

<!-- TODO(you): add screenshots, a demo GIF, or a short demo video here. -->

## Google Cloud setup

You need a Desktop-app OAuth client to authenticate with your own Gmail account.

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a
   project (or pick an existing one).
2. Enable the Gmail API: APIs & Services > Library > search "Gmail API" > Enable.
3. Configure the OAuth consent screen: APIs & Services > OAuth consent screen.
   - User type: External.
   - Fill in the required app info (name, support email).
   - Add these scopes:
     - `https://www.googleapis.com/auth/gmail.readonly`
     - `https://www.googleapis.com/auth/gmail.settings.basic`
     - `https://www.googleapis.com/auth/gmail.modify`
   - Under Publishing status, click "Publish App" to move it to Production. This
     keeps the app unverified but avoids the 7-day refresh token expiry that
     applies to apps left in Testing mode. Google may show an "unverified app"
     warning during login since this is a personal tool, that is expected. Click
     through Advanced > Go to (app name).
4. Create credentials: APIs & Services > Credentials > Create Credentials >
   OAuth client ID.
   - Application type: Desktop app.
   - Download the resulting JSON and save it as `credentials.json` in the
     project root (a `credentials.json.example` is included as a template).

## Install

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run the web app

```bash
python3 run_webapp.py
```

Then open `http://127.0.0.1:5000` in your browser. On first use, a browser window
opens for you to sign in and approve access; the resulting token is cached in
`token.json` so you won't need to sign in again. The server only ever binds to
127.0.0.1 and is never exposed on a public or network-reachable interface.

The flow: enter how many recent messages to scan, review the ranked list (split
into Bulk and Other senders), choose unsubscribe/archive/trash per sender, review
an exact confirmation preview, and confirm.

## Command-line tools

The same core logic is also available from the terminal, one script per step:

| Script | What it does |
|---|---|
| `cli.py` | Scan your inbox and rank bulk/subscription senders by volume |
| `unsubscribe_cli.py` | Send one-click unsubscribe requests to selected senders |
| `backlog_cli.py` | Archive (default) or trash (`--trash`) selected senders' existing backlog |
| `filter_cli.py` | Create Gmail filters that archive future mail from selected senders |

Each supports `--dry-run` and `--select` for scripted, non-interactive use. Run
any of them with `--help` for the full option list.

## Safety and scope

This tool acts on your real Gmail account, so here's exactly what it can do and
what stops it from doing more than you asked:

- **Scopes requested**: `gmail.readonly`, `gmail.settings.basic`, and
  `gmail.modify`. Nothing broader.
- **What it can do**: unsubscribe (one-click only, never guessed), archive
  (remove from inbox, recoverable in All Mail), and trash (move to Gmail Trash,
  recoverable for about 30 days).
- **What it never does**: permanently delete anything. `batchDelete` and
  `messages.delete` are never called anywhere in this codebase. It also never
  sends mail on your behalf.
- **Nothing happens without confirmation**: the web UI shows an exact preview
  (live counts, per-sender actions) before you confirm, and trashing requires
  separately typing "TRASH". The CLIs have the equivalent y/N confirmation (or
  `--dry-run`, which sends/changes nothing).
- **Bulk vs. personal**: senders are only auto-defaulted to action if they're
  one-click-eligible bulk senders. Anyone who doesn't clearly look like a bulk
  sender defaults to no action selected.
- **This is a single-user, local tool.** It is not a hosted or multi-user
  service. Each person who runs it authenticates with their own Google account
  and credentials, stored only on their own machine (`credentials.json` and
  `token.json` are gitignored and never committed).

See `CLAUDE.md` for the full architecture and safety rules this project is built
against.

## Credits

All GIFs and art featured in this project were created by the developer using
Piskelapp.com.
