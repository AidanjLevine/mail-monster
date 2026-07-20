import secrets

RUNS: dict[str, dict] = {}


def new_run_id() -> str:
    return secrets.token_hex(16)


def create_run(run_id: str) -> dict:
    run = {
        "records": [],
        "selections": None,
        "preview": None,
        "results": None,
    }
    RUNS[run_id] = run
    return run


def get_run(run_id: str | None) -> dict | None:
    if not run_id:
        return None
    return RUNS.get(run_id)


def delete_run(run_id: str | None) -> None:
    if run_id:
        RUNS.pop(run_id, None)
