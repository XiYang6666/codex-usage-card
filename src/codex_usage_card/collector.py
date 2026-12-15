import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path


def collect(home, root):
    models, totals, days = Counter(), Counter(), Counter()
    records = defaultdict(list)
    for directory in ("sessions", "archived_sessions"):
        for path in (home / directory).rglob("*.jsonl"):
            with path.open("rb") as stream:
                header = stream.readline()
                if not header.endswith(b"\n"):
                    continue
                first = json.loads(header)
                if first.get("type") != "session_meta":
                    continue
                meta = first["payload"]
                cwd = Path(meta.get("cwd") or "")
                if not cwd.is_absolute() or not cwd.is_relative_to(root):
                    continue
                session = meta["id"]
                model = "unknown"
                for line in stream:
                    # A live session may still be writing the last record.
                    if not line.endswith(b"\n") or (
                        b'"turn_context"' not in line and b'"token_count"' not in line
                    ):
                        continue
                    event = json.loads(line)
                    payload = event["payload"]
                    if event["type"] == "turn_context":
                        model = (payload.get("model") or "unknown").split("/")[-1]
                    elif (
                        event["type"] == "event_msg"
                        and payload.get("type") == "token_count"
                    ):
                        usage = (payload.get("info") or {}).get("total_token_usage")
                        if not usage:
                            continue
                        stamp = event["timestamp"]
                        inherited = (
                            meta.get("forked_from_id") and stamp < meta["timestamp"]
                        )
                        records[session].append(
                            (stamp, None if inherited else model, usage)
                        )

    # Resuming a session can create another file with overlapping cumulative totals.
    sessions = 0
    for events in records.values():
        previous = Counter()
        counted = False
        for stamp, model, usage in sorted(events, key=lambda row: row[0]):
            if usage["total_tokens"] <= previous["total_tokens"]:
                continue
            current = Counter(usage)
            delta = current - previous
            previous = current
            if model is not None:
                counted = True
                models[model] += delta["total_tokens"]
                totals.update(delta)
                days[date.fromisoformat(stamp[:10])] += delta["total_tokens"]
        sessions += counted
    return models, totals, days, sessions
