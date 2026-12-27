#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

#
# Read-only health checks. A reader that cannot answer raises: it never returns 0 or false for that
#

import contextlib
import http.client
import json
import os
import re
import signal
import sys
import time

import agent
import sympa_lists

STUCK_AFTER = 3600

_AT = r"(?:@|%40)"
_DOMAIN = r'(?:\[[^\]]*\]|[^\s<>"(),;:\[\]]*)'
_ADDRESS = re.compile(
    rf'(?P<quoted>"(?:[^"\\]|\\.)*"{_AT}{_DOMAIN})'
    rf'|(?P<angle><[^<>]*{_AT}[^<>]*>)'
    rf'|[^\s<>"(),;:\[\]]*{_AT}{_DOMAIN}'
)


# Not a TimeoutError or OSError: the Redis client catches those and may retry with no limit left
class TimeLimit(Exception):
    pass


@contextlib.contextmanager
def time_limit(seconds):
    """Stop a blocked call, for the libraries that take no timeout"""
    def expire(signum, frame):
        raise TimeLimit(f"no answer after {seconds} s")

    previous = signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def hide_addresses(text):
    return _ADDRESS.sub(lambda match: "<...>" if match["angle"] else "...", text)


def read(name, func):
    """Value of func, or None with one warning"""
    try:
        return func()
    except Exception as ex:
        # One line: journald applies the priority to the first one only
        error = " ".join(hide_addresses(str(ex)).split())
        print(agent.SD_WARNING + f"Cannot read {name}: {error}", file=sys.stderr)
        return None


def web_answers():
    """True or False, raises when the web container does not run"""
    connection = http.client.HTTPConnection("127.0.0.1", int(os.environ["TCP_PORT"]), timeout=5)
    try:
        with time_limit(5):
            # Sympa takes this agent for a crawler and stores no session
            connection.request("GET", "/sympa", headers={
                "Host": os.environ["TRAEFIK_HOST"], "User-Agent": "Python-urllib"})
            status = connection.getresponse().status
        if 200 <= status < 400:
            return True
        answer = f"HTTP status {status}"
    except Exception as ex:
        answer = str(ex)
    finally:
        connection.close()

    with time_limit(5):
        proc = sympa_lists.podman("container", "inspect", "--format", "{{.State.Running}}", "wwsympa-app")
    if proc.returncode == 0 and proc.stdout.strip() == "true":
        return False
    raise RuntimeError(f"{answer}, and wwsympa-app is not running")


def list_counts(domain):
    with time_limit(10):
        rows = sympa_lists.list_rows(domain)
    return {"total": len(rows), "subscriptions": sum(int(count or 0) for _, _, count in rows)}


def parse_queue(output, now):
    """Counters of `postqueue -j`, without the messages for .invalid addresses only"""
    waiting = 0
    stuck = []
    for line in output.splitlines():
        message = json.loads(line)
        recipients = [recipient for recipient in message["recipients"]
                      if not recipient["address"].lower().endswith(".invalid")]
        if not recipients:
            continue
        waiting += 1
        if now - message["arrival_time"] > STUCK_AFTER:
            stuck.append((message["arrival_time"], recipients))

    reason = None
    if stuck:
        oldest = min(stuck, key=lambda item: item[0])[1]
        reason = next((hide_addresses(r["delay_reason"]) for r in oldest if r.get("delay_reason")), None)
    return {"waiting": waiting, "stuck": len(stuck), "stuck_reason": reason}


def queue_counts():
    with time_limit(10):
        proc = sympa_lists.podman("exec", "postfix-app", "postqueue", "-j")
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip())
    return parse_queue(proc.stdout, time.time())
