# Gmail Cleanup Tool

## Project overview
A phased Gmail inbox cleanup tool. Phase 1 is a read-only tool that scans the inbox,
identifies bulk/subscription senders, and prints a ranked list of who sends the most
email. Phase 1 is complete.

Phase 2 is complete: a confirm step (filter_cli.py) lets the user select senders from
a prior scan (senders.json) and creates a Gmail filter per selected sender that
archives future mail from them (removes the INBOX label; mail is kept in All Mail).
Filters only affect mail that arrives after creation, the existing backlog is
untouched. Created filters are logged to filters_created.json (sender email, filter
id, timestamp) as an audit trail and a basis for a future undo feature.

Phase 3 is complete: unsubscribe_cli.py lets the user select senders from senders.json
and sends an RFC 8058 one-click unsubscribe POST (List-Unsubscribe=One-Click) to each
selected sender that is one-click eligible (one_click_supported is true and it has an
https unsubscribe URL). Senders that are not one-click eligible are skipped with a
reason, never guessed at. This phase adds no Gmail scope: it is a plain HTTPS POST to
the sender's own URL and never touches the Google account or credentials/token files.
Every attempt (success or failure) is logged to unsubscribed.json (email, url, status,
timestamp) as an audit trail. A 2xx response is treated as accepted, not as a
guarantee the sender honors it.

Phase 4 is complete: backlog_cli.py lets the user select senders fresh from senders.json
and sweep their EXISTING inbox messages (not just future mail). It fetches a live inbox
count per sender at preview time (never trusts the stale senders.json count) via
from:<email> in:inbox, then either archives (default: removeLabelIds ["INBOX"], batched
via batchModify) or trashes (opt-in via --trash, one users.messages.trash call per
message since Gmail has no batch-trash endpoint) matching messages. Trash moves mail to
Gmail's Trash (recoverable for about 30 days), never permanent deletion; batchDelete and
messages.delete are never used. All Gmail API calls retry with exponential backoff on
429/500/502/503. Every sweep is logged to backlog_swept.json (sender email, action,
messages affected, any per-sender errors, timestamp), written incrementally.

Phase 5 is in progress: a local Flask web UI (webapp/, run_webapp.py) is a thin
interface layer over the exact same core functions the CLIs use. It adds no new Gmail
scope beyond phase 4's (readonly, settings.basic, modify already cover scanning,
unsubscribing, archiving, and trashing). It binds to 127.0.0.1 only and is never to be
exposed on a public host. CSRF protection (Flask-WTF) covers every state-changing POST.
A rescan through the web UI overwrites senders.json exactly like the CLI does; the
append-only audit logs (filters_created.json, unsubscribed.json, backlog_swept.json)
are untouched by a rescan. The final action-execution step (/confirm/run/execute) now
performs real actions: it calls the same tested core functions the CLIs use
(unsubscribe_one_click, sweep_sender / sweep_sender_by_ids), respecting the chosen
scope and each sender's selections exactly as the confirmation preview showed them.
Every result is appended to the existing audit logs (unsubscribed.json,
backlog_swept.json) via the existing incremental-append functions, one sender at a
time, so an interrupted run is still logged. A single sender's failure does not abort
the rest of the run.

The web UI's confirmation page offers a scope choice for archive/trash actions:
- Full inbox (default): acts on every message currently in the inbox from a selected
  sender (from:<email> in:inbox), same as backlog_cli.py. This is the real, current
  backlog and can be larger than what was scanned, since scanning is only a sample
  used to find and rank senders.
- Sample only (opt-in): acts only on the specific messages that were part of the scan
  sample for that sender. To support this, SenderRecord now carries message_ids (the
  Gmail ids of the messages that were scanned into it). Both the preview and the
  action intersect that list with the live inbox at the time they run
  (preview_sweep_by_ids, sweep_sender_by_ids in core/backlog.py), so a sampled message
  that was already archived or trashed some other way is simply skipped, never
  double-counted or erroneously retried.
This scope choice is webapp-only for now; backlog_cli.py keeps its original
always-full-inbox behavior.

The web UI has a light visual theme in place (Google-inspired, not a clone: no Google
logo/brand marks/Product Sans, just a calm neutral palette with sparing blue/red/
yellow/green accents, Inter via Google Fonts, soft rounded cards, light row separators
instead of heavy gridlines). Every color lives in a CSS variable in :root in
webapp/static/style.css; no rule hardcodes a hex value. Dark mode is not implemented
yet but is a planned drop-in: a future @media (prefers-color-scheme: dark) block just
needs to redefine the same :root variables, no other CSS or template changes required.
Meaning is never conveyed by color alone (e.g. the "not one-click eligible" badge
carries its own text label, not just a color).

## Architecture rule
Core logic stays separate from the interface. Authentication, scanning, and analysis
live in a core module that returns plain Python data structures. The CLI (and any
future web UI) is a thin layer that only formats and prints what the core returns.
Never let presentation code (argparse, print formatting, HTTP handlers) hold business
logic. New phases should add core functions and thin interface code around them,
not rewrite existing core logic.

## Safety rules
- Never commit credentials.json, token.json, senders.json, filters_created.json,
  unsubscribed.json, or backlog_swept.json.
- Never widen the OAuth scope beyond what the current phase needs.
- Always ask before adding any code that sends mail or that permanently deletes
  anything (batchDelete, messages.delete are never to be used).
- Phase 1 is strictly read-only: gmail.readonly scope only, no write actions.
- Phase 2 holds gmail.readonly plus gmail.settings.basic (the scope for managing
  filters). It is authorized only to create Gmail filters, and only for future mail;
  it does not touch the existing backlog. Nothing is created without an explicit y/N
  confirmation from the user in filter_cli.py (or --dry-run, which creates nothing).
- Phase 3 adds no new scope and does not call the Gmail API at all. It is authorized
  only to send RFC 8058 one-click unsubscribe POSTs, only to senders whose stored
  metadata already shows one-click support with an https URL. It must never attempt
  mailto unsubscribes, plain-link unsubscribes, or send email. Nothing is sent without
  an explicit y/N confirmation from the user in unsubscribe_cli.py (or --dry-run,
  which sends nothing).
- Phase 4 holds gmail.readonly, gmail.settings.basic, and gmail.modify. It is
  authorized to archive (default) or trash (opt-in) EXISTING inbox messages for
  selected senders, in backlog_cli.py only. Archive is the only default action.
  Trash requires both --trash on the command line AND typing the word TRASH at a
  second interactive confirmation; without both, the tool archives instead. Trash
  moves mail to Gmail's Trash (recoverable ~30 days), it is never permanent
  deletion. Nothing is acted on without the standard y/N confirmation (or
  --dry-run, which acts on nothing but still shows live counts).
- Phase 5 (the web UI) adds no scope beyond phase 4's. The Flask server must only
  ever bind to 127.0.0.1, never 0.0.0.0 or any public interface. Every state-changing
  route requires a valid CSRF token. The action-execution step (/confirm/run/execute)
  is wired to real unsubscribe/archive/trash calls via the same tested core functions
  as the CLIs. Archive-default/trash-opt-in and the typed-TRASH confirmation gate
  (enforced in /confirm/run/start, before execute is ever reached) still apply; no
  batchDelete or messages.delete is used anywhere in this path.

## Working preferences
- Keep changes concise and targeted, one issue at a time rather than large rewrites.
- Do not use em dashes in generated text, docs, or comments.

## Setup facts
- Python 3.10+
- OAuth client is a Desktop-app client.
- credentials.json lives in the project root and is gitignored.
