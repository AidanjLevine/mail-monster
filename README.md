# Gmail Cleanup Tool

A phased Gmail inbox cleanup tool. Phase 1 is a read-only scan that ranks your
bulk/subscription senders by how much mail they send you. Later phases add
unsubscribe actions and filter creation, and a web UI on top of the same core.

## Google Cloud setup

You need a Desktop-app OAuth client to authenticate with your own Gmail account.

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a
   project (or pick an existing one).
2. Enable the Gmail API: APIs & Services > Library > search "Gmail API" > Enable.
3. Configure the OAuth consent screen: APIs & Services > OAuth consent screen.
   - User type: External.
   - Fill in the required app info (name, support email).
   - Add the scope `https://www.googleapis.com/auth/gmail.readonly`.
   - Under Publishing status, click "Publish App" to move it to Production. This
     keeps the app unverified but avoids the 7-day refresh token expiry that
     applies to apps left in Testing mode. Google may show an "unverified app"
     warning during login since this is a personal tool, that is expected. Click
     through Advanced > Go to (app name).
4. Create credentials: APIs & Services > Credentials > Create Credentials >
   OAuth client ID.
   - Application type: Desktop app.
   - Download the resulting JSON and save it as `credentials.json` in the
     project root.

## Install

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python3 cli.py
```

On the first run, a browser window opens for you to sign in and approve the
`gmail.readonly` scope. The resulting token is cached in `token.json` so you
will not need to sign in again on later runs.

### Options

```
--query           Gmail search query (default: category:promotions)
--lookback        Gmail lookback filter (default: newer_than:1y)
--max-messages    Maximum messages to scan (default: 300)
--top             Number of senders to display (default: 25)
--output          Where to save full results (default: senders.json)
--credentials     Path to OAuth client credentials (default: credentials.json)
--token           Path to cached token file (default: token.json)
```

Example: scan the last 6 months of everything, up to 1000 messages:

```bash
python3 cli.py --query "" --lookback newer_than:6m --max-messages 1000
```

## Output

The CLI prints a ranked table of senders by message count, along with the last
received date and any unsubscribe methods detected (one-click, link, mailto).
Full results, including sample subjects, are saved to `senders.json` so later
phases and a future web UI can reuse a scan without re-fetching from Gmail.

## Troubleshooting

- "Could not find credentials.json": follow the Google Cloud setup steps above
  and make sure the file is in the project root.
- "Your saved Gmail token has expired or been revoked": delete `token.json`
  and re-run the tool to re-authorize.

## Scope and safety

This tool requests only `https://www.googleapis.com/auth/gmail.readonly` and
never modifies, deletes, archives, or sends mail. See `CLAUDE.md` for the
project's architecture and safety rules.

## Credits

All GIFS and art featured in this project was created by the developer using Piskelapp.com.