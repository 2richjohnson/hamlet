"""A stand-in for the Pat Winlink client's command line, for tests and --sim.

It behaves like the parts of Pat 1.1 that HAMLET uses:
  pat [--config FILE] [--mbox DIR] [--send-only] compose -s SUBJECT ADDR...   (body on stdin)
  pat [--config FILE] [--mbox DIR] [--send-only] connect telnet
  pat --config FILE configure      (answers the "guided setup?" prompt from stdin, writes a default config)

Like real Pat, `connect` with no secure_login_password offers to activate a NEW account and keeps asking
on stdin; it gives up when stdin says "a" (abort) or ends. FAKEPAT_FAIL=1 makes connects fail (no network).
Every connect is appended to <mbox>/connects.log so tests can count them.
"""
from __future__ import annotations

import json
import os
import random
import string
import sys
import time
from pathlib import Path

DEFAULT: dict = {"mycall": "", "secure_login_password": "", "locator": "", "http_addr": "localhost:8080",
           "connect_aliases": {"telnet": "telnet://{mycall}:***@cms.winlink.org:8772/wl2k"}, "listen": []}


def main(argv: list[str]) -> int:
    cfg = Path(os.path.expanduser("~/.config/pat/config.json"))
    mbox = None
    send_only = False
    args = list(argv)
    while args and args[0].startswith("--"):
        a = args.pop(0)
        if a == "--config":
            cfg = Path(args.pop(0))
        elif a == "--mbox":
            mbox = Path(args.pop(0))
        elif a == "--send-only":
            send_only = True
        else:
            args.pop(0) if a in ("--log", "--event-log", "--mycall") else None
    if not args:
        print("usage: pat command", file=sys.stderr)
        return 2
    cmd, rest = args[0], args[1:]
    if cmd == "version":
        print("Pat v1.1.0 (fake) - HAMLET simulator")
        return 0
    if cmd == "configure":
        print("Hello there! Do you want to be guided through the basic setup?\nRun 'pat init'? (Y/n): ", end="")
        sys.stdin.readline()
        if not cfg.exists():
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text(json.dumps(DEFAULT, indent=2), encoding="utf-8")
            cfg.chmod(0o600)
        return 0
    conf = json.loads(cfg.read_text(encoding="utf-8")) if cfg.exists() else dict(DEFAULT)
    call = conf.get("mycall", "").upper()
    if not call:
        print("Missing mycall", file=sys.stderr)
        return 1
    box = (mbox or cfg.parent / "mailbox") / call
    if cmd == "compose":
        subj, to = "", []
        while rest:
            a = rest.pop(0)
            if a in ("-s", "--subject"):
                subj = rest.pop(0)
            else:
                to.append(a)
        body = sys.stdin.read()
        mid = "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(12))
        (box / "out").mkdir(parents=True, exist_ok=True)
        (box / "out" / f"{mid}.b2f").write_text(
            f"Mid: {mid}\r\nFrom: {call}\r\nSubject: {subj}\r\n" + "".join(f"To: {t}\r\n" for t in to)
            + f"Type: Private\r\n\r\n{body}")
        print("Message posted")
        return 0
    if cmd == "connect":
        log = (mbox or cfg.parent / "mailbox") / "connects.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a") as f:
            f.write(f"{time.time()} {' '.join(rest)} send_only={send_only}\n")
        if not conf.get("secure_login_password"):
            print("If you continue, an over-the-air activation will be initiated ...")
            for _ in range(1000):
                print("Answer [c(ontinue), a(bort)]: ", end="", flush=True)
                line = sys.stdin.readline()
                if not line or line.strip().lower().startswith("a"):
                    return 1
            return 1
        if os.environ.get("FAKEPAT_FAIL"):
            print("Unable to establish connection to remote: dial tcp: lookup cms.winlink.org: no such host")
            return 1
        out = box / "out"
        sent = box / "sent"
        sent.mkdir(parents=True, exist_ok=True)
        n = 0
        for m in sorted(out.glob("*.b2f")) if out.exists() else []:
            m.rename(sent / m.name)
            n += 1
        print(f"Connected to CMS ... sent {n} message(s)")
        return 0
    print(f"unknown command {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
