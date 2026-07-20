#!/usr/bin/env python3
from webapp import create_app

app = create_app()

if __name__ == "__main__":
    # Local-only. This server can archive, trash, and unsubscribe on the user's real
    # Gmail account, so it must only ever bind to 127.0.0.1 and must never be exposed
    # on 0.0.0.0, a public host, or a network interface reachable by other machines.
    app.run(host="127.0.0.1", port=5000, debug=False)
