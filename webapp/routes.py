import io
from datetime import datetime, timezone

from flask import redirect, render_template, request, send_file, session, url_for
from googleapiclient.errors import HttpError

from core import (
    append_backlog_record,
    append_unsubscribe_record,
    is_one_click_eligible,
    load_backlog_records,
    load_unsubscribe_records,
    plan_unsubscribes,
    preview_sweep,
    preview_sweep_by_ids,
    save_senders,
    scan_inbox,
    sweep_sender,
    sweep_sender_by_ids,
    unsubscribe_one_click,
)
from core.auth import AuthError, get_service
from core.backlog import PAST_TENSE

from .state import create_run, delete_run, get_run, new_run_id

MIN_MESSAGES = 10
MAX_MESSAGES = 2000


def register_routes(app):
    @app.route("/", methods=["GET", "POST"])
    def home():
        error = None
        if request.method == "POST":
            raw = request.form.get("message_count", "").strip()
            try:
                count = int(raw)
            except ValueError:
                count = None

            if count is None or count < MIN_MESSAGES or count > MAX_MESSAGES:
                error = f"Enter a valid whole number between {MIN_MESSAGES} and {MAX_MESSAGES}."
            else:
                session["scan_count"] = count
                return redirect(url_for("clean_loading"))

        return render_template(
            "home.html", error=error, min_count=MIN_MESSAGES, max_count=MAX_MESSAGES
        )

    @app.route("/instructions")
    def instructions():
        return render_template("instructions.html")

    @app.route("/clean")
    def clean_loading():
        if "scan_count" not in session:
            return redirect(url_for("home"))
        return render_template("clean_loading.html")

    @app.route("/clean/scan", methods=["POST"])
    def clean_scan():
        count = session.get("scan_count")
        if not count:
            return redirect(url_for("home"))

        delete_run(session.get("run_id"))

        try:
            service = get_service()
            email_address = service.users().getProfile(userId="me").execute().get("emailAddress", "")
        except AuthError as e:
            return render_template("error.html", message=str(e))
        except HttpError as e:
            return render_template("error.html", message=f"Gmail API error: {e}")

        try:
            records = scan_inbox(max_messages=count)
        except AuthError as e:
            return render_template("error.html", message=str(e))
        except HttpError as e:
            return render_template("error.html", message=f"Gmail API error: {e}")

        save_senders(records, "senders.json")

        run_id = new_run_id()
        session["run_id"] = run_id
        run = create_run(run_id)
        run["records"] = records
        run["email_address"] = email_address

        return redirect(url_for("clean_table"))

    @app.route("/restart")
    def restart():
        delete_run(session.get("run_id"))
        session.pop("scan_count", None)
        session.pop("run_id", None)
        return redirect(url_for("home"))

    @app.route("/clean/table")
    def clean_table():
        run = get_run(session.get("run_id"))
        if not run:
            return redirect(url_for("home"))

        records = run["records"]
        selections = run.get("selections") or {}

        # Already-acted-on detection: read-only pass over the existing audit logs,
        # no Gmail calls. Only a genuinely successful/effective prior action counts
        # -- a failed unsubscribe attempt or a 0-affected sweep shouldn't claim the
        # sender was already handled.
        already_unsubscribed = {
            r["email"] for r in load_unsubscribe_records() if r.get("status") == "success"
        }
        prior_actions_by_email: dict[str, set[str]] = {}
        for r in load_backlog_records():
            if r.get("affected", 0) > 0:
                prior_actions_by_email.setdefault(r["email"], set()).add(r["action"])

        rows = []
        for i, record in enumerate(records):
            sel = selections.get(record.email, {})
            eligible = is_one_click_eligible(record)
            # Bulk (one-click eligible) senders keep the existing safe bulk defaults.
            # Other senders default fully off so nothing acts on a possibly-personal
            # contact unless the user deliberately turns it on.
            default_on = eligible
            prior_actions = sorted(
                PAST_TENSE[a] for a in prior_actions_by_email.get(record.email, ())
            )
            rows.append(
                {
                    "index": i,
                    "email": record.email,
                    "display_name": record.display_name or record.email,
                    "count": record.count,
                    "last_received": record.last_received.strftime("%Y-%m-%d")
                    if record.last_received
                    else "unknown",
                    "last_received_sort": record.last_received.isoformat()
                    if record.last_received
                    else "",
                    "eligible": eligible,
                    "already_unsubscribed": record.email in already_unsubscribed,
                    "prior_actions": prior_actions,
                    "unsubscribe": sel.get("unsubscribe", default_on),
                    "archive": sel.get("archive", default_on),
                    "trash": sel.get("trash", False),
                }
            )

        return render_template("clean_table.html", rows=rows, scope=run.get("scope", "full_inbox"))

    @app.route("/confirm/collect", methods=["POST"])
    def confirm_collect():
        run = get_run(session.get("run_id"))
        if not run:
            return redirect(url_for("home"))

        records = run["records"]
        selections = {}
        for i, record in enumerate(records):
            selections[record.email] = {
                "unsubscribe": request.form.get(f"row-{i}-unsubscribe") == "on",
                "archive": request.form.get(f"row-{i}-archive") == "on",
                "trash": request.form.get(f"row-{i}-trash") == "on",
            }
        run["selections"] = selections

        scope = request.form.get("scope", "full_inbox")
        if scope not in ("full_inbox", "sample_only"):
            scope = "full_inbox"
        run["scope"] = scope

        return redirect(url_for("confirm_preview_loading"))

    @app.route("/confirm/preview/loading")
    def confirm_preview_loading():
        run = get_run(session.get("run_id"))
        if not run or not run.get("selections"):
            return redirect(url_for("home"))
        return render_template("confirm_loading.html")

    @app.route("/confirm/preview/execute", methods=["POST"])
    def confirm_preview_execute():
        run = get_run(session.get("run_id"))
        if not run or not run.get("selections"):
            return redirect(url_for("home"))

        records = run["records"]
        selections = run["selections"]
        scope = run.get("scope", "full_inbox")

        unsubscribe_targets = [r for r in records if selections[r.email]["unsubscribe"]]
        archive_targets = [r for r in records if selections[r.email]["archive"]]
        trash_targets = [r for r in records if selections[r.email]["trash"]]

        unsub_plans = plan_unsubscribes(unsubscribe_targets)
        unsub_eligible = [p for p in unsub_plans if p.action == "unsubscribe"]
        unsub_skipped = [p for p in unsub_plans if p.action == "skip"]

        try:
            service = get_service()
        except AuthError as e:
            return render_template("error.html", message=str(e))

        sweep_preview_fn = preview_sweep_by_ids if scope == "sample_only" else preview_sweep

        try:
            archive_previews = sweep_preview_fn(service, archive_targets)
            trash_previews = sweep_preview_fn(service, trash_targets)
        except HttpError as e:
            return render_template("error.html", message=f"Gmail API error: {e}")

        preview = {
            "scope": scope,
            "unsubscribe_count": len(unsub_eligible),
            "unsubscribe_targets": unsub_eligible,
            "unsubscribe_skipped": unsub_skipped,
            "archive_sender_count": len(archive_targets),
            "archive_message_count": sum(p.count for p in archive_previews),
            "archive_previews": archive_previews,
            "trash_sender_count": len(trash_targets),
            "trash_message_count": sum(p.count for p in trash_previews),
            "trash_previews": trash_previews,
        }
        run["preview"] = preview

        return render_template("confirm.html", preview=preview, trash_error=None)

    @app.route("/confirm/run/start", methods=["POST"])
    def confirm_run_start():
        run = get_run(session.get("run_id"))
        if not run or not run.get("preview"):
            return redirect(url_for("home"))

        preview = run["preview"]
        if preview["trash_sender_count"] > 0:
            typed = request.form.get("typed_trash", "")
            if typed != "TRASH":
                return render_template(
                    "confirm.html",
                    preview=preview,
                    trash_error="You must type TRASH exactly to confirm trashing.",
                )

        return redirect(url_for("confirm_run_loading"))

    @app.route("/confirm/run/loading")
    def confirm_run_loading():
        run = get_run(session.get("run_id"))
        if not run or not run.get("preview"):
            return redirect(url_for("home"))
        return render_template("run_loading.html")

    @app.route("/confirm/run/execute", methods=["POST"])
    def confirm_run_execute():
        run = get_run(session.get("run_id"))
        if not run or not run.get("preview"):
            return redirect(url_for("home"))

        records = run["records"]
        selections = run["selections"]
        scope = run.get("scope", "full_inbox")
        records_by_email = {r.email: r for r in records}

        # Same target derivation confirm_preview_execute uses, re-run against the same
        # unchanged selections -- what happens here matches what the preview showed.
        unsubscribe_targets = [r for r in records if selections[r.email]["unsubscribe"]]
        archive_targets = [r for r in records if selections[r.email]["archive"]]
        trash_targets = [r for r in records if selections[r.email]["trash"]]

        unsubscribed = []
        unsubscribe_failures = []

        for plan in plan_unsubscribes(unsubscribe_targets):
            if plan.action != "unsubscribe":
                # Not one-click eligible -- never attempted, never guessed at.
                continue
            record = records_by_email[plan.email]
            result = unsubscribe_one_click(record)

            append_unsubscribe_record({
                "email": result.email,
                "url": result.url,
                "status": result.status,
                "http_status": result.http_status,
                "error": result.error,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })

            if result.status == "success":
                unsubscribed.append({"email": result.email, "display_name": record.display_name})
            else:
                unsubscribe_failures.append({
                    "email": result.email,
                    "display_name": record.display_name,
                    "error": result.error or f"HTTP {result.http_status}",
                })

        archived = []
        trashed = []

        if archive_targets or trash_targets:
            try:
                service = get_service()
            except AuthError as e:
                return render_template("error.html", message=str(e))

            def sweep(record, action):
                try:
                    if scope == "sample_only":
                        result = sweep_sender_by_ids(service, record.email, record.message_ids, action)
                    else:
                        result = sweep_sender(service, record.email, action)
                    return result.affected, result.errors
                except HttpError as e:
                    # A single sender's failure (e.g. during the inbox listing call,
                    # which isn't covered by sweep_sender's own per-batch retry/catch)
                    # must not abort the run for every other selected sender.
                    return 0, [str(e)]

            for record in archive_targets:
                affected, errors = sweep(record, "archive")
                append_backlog_record({
                    "email": record.email,
                    "action": "archive",
                    "affected": affected,
                    "errors": errors,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                })
                archived.append({
                    "email": record.email, "display_name": record.display_name,
                    "count": affected, "errors": errors,
                })

            for record in trash_targets:
                affected, errors = sweep(record, "trash")
                append_backlog_record({
                    "email": record.email,
                    "action": "trash",
                    "affected": affected,
                    "errors": errors,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                })
                trashed.append({
                    "email": record.email, "display_name": record.display_name,
                    "count": affected, "errors": errors,
                })

        run["results"] = {
            "unsubscribed": unsubscribed,
            "unsubscribe_failures": unsubscribe_failures,
            "archived": archived,
            "trashed": trashed,
        }

        return redirect(url_for("summary"))

    @app.route("/summary")
    def summary():
        run = get_run(session.get("run_id"))
        if not run or not run.get("results"):
            return redirect(url_for("home"))
        return render_template("summary.html", results=run["results"])

    @app.route("/summary/download")
    def summary_download():
        run = get_run(session.get("run_id"))
        if not run:
            return redirect(url_for("home"))

        text = _build_summary_text(run)
        buffer = io.BytesIO(text.encode("utf-8"))
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype="text/plain",
            as_attachment=True,
            download_name="gmail_cleanup_summary.txt",
        )


def _build_summary_text(run: dict) -> str:
    results = run.get("results") or {}
    email_address = run.get("email_address") or "unknown"
    date_str = datetime.now().strftime("%Y-%m-%d")

    lines = []
    lines.append("Gmail Cleanup Summary")
    lines.append(f"Date: {date_str}")
    lines.append(f"Account: {email_address}")
    lines.append("")

    lines.append("UNSUBSCRIBED")
    lines.append("-" * 40)
    unsubscribed = results.get("unsubscribed") or []
    if unsubscribed:
        for item in unsubscribed:
            name = item.get("display_name") or item["email"]
            lines.append(f"  {name} <{item['email']}>")
    else:
        lines.append("  None")
    lines.append("")

    lines.append("ARCHIVED / TRASHED")
    lines.append("-" * 40)
    archived = {a["email"]: a for a in (results.get("archived") or [])}
    trashed = {t["email"]: t for t in (results.get("trashed") or [])}
    all_emails = sorted(set(archived) | set(trashed))
    if all_emails:
        for email in all_emails:
            name = (archived.get(email) or trashed.get(email) or {}).get("display_name", email)
            parts = []
            if email in archived:
                parts.append(f"archived {archived[email].get('count', 0)}")
            if email in trashed:
                parts.append(f"trashed {trashed[email].get('count', 0)}")
            lines.append(f"  {name} <{email}>: {', '.join(parts)} message(s)")
    else:
        lines.append("  None")
    lines.append("")

    lines.append("FAILED UNSUBSCRIBES")
    lines.append("-" * 40)
    failures = results.get("unsubscribe_failures") or []
    if failures:
        for f in failures:
            name = f.get("display_name") or f["email"]
            lines.append(f"  {name} <{f['email']}>: {f.get('error', 'unknown error')}")
    else:
        lines.append("  None")
    lines.append("")

    lines.append("SENDERS SCANNED THIS SESSION")
    lines.append("-" * 40)
    for record in run.get("records", []):
        last = record.last_received.strftime("%Y-%m-%d") if record.last_received else "unknown"
        name = record.display_name or record.email
        lines.append(f"  {name} <{record.email}> - {record.count} messages, last received {last}")

    return "\n".join(lines)
