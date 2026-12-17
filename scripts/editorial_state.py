#!/usr/bin/env python3
"""
Editorial team state + concurrency controller for habrforever.com.

Single source of truth for the editorial pipeline (survives agent restarts;
conversation history is never the state source). SQLite, WAL mode.

Usage:
  editorial_state.py init
  editorial_state.py create-task --id <ARTID> --topic <topic> --title "..."
  editorial_state.py set-stage --id <ARTID> --stage <STAGE>
  editorial_state.py approve --id <ARTID> --approval approved|rejected|pending
  editorial_state.py record-error --id <ARTID> --message "..."
  editorial_state.py show --id <ARTID>
  editorial_state.py list [--stage <STAGE>]
  editorial_state.py acquire --agent <NAME> --id <ARTID> [--emergency]
  editorial_state.py heartbeat --agent <NAME> --id <ARTID>
  editorial_state.py release --agent <NAME> --id <ARTID>
  editorial_state.py queue --agent <NAME> --id <ARTID>   # enqueue, no slot
  editorial_state.py recover                             # release stale slots, revive queued
  editorial_state.py slots
  editorial_state.py events [--tail N]
  editorial_state.py file-lock --id <ARTID> --owner <AGENT>   # acquire per-article write lock
  editorial_state.py file-unlock --id <ARTID> --owner <AGENT>
  editorial_state.py status                               # human-readable full status

Concurrency policy (hard limits, enforced in acquire()):
  MAX_ACTIVE = 3            # normal working limit
  MAX_TOTAL  = 4            # absolute ceiling incl. 1 reserved slot
  The reserved 4th slot is NEVER handed out by acquire(): it exists so a
  stuck orchestrator can always run one emergency task via --emergency
  (e.g. recovery of a wedged pipeline), and is expected to stay free.
  Tasks that cannot get a slot go to the queue; `recover` revives queued
  tasks when slots free up (caller re-runs acquire).
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("EDITORIAL_STATE_DB", ROOT / ".editorial" / "state.sqlite"))

MAX_ACTIVE = 3
MAX_TOTAL = 4
HEARTBEAT_TIMEOUT = 900  # seconds; stale slot => released by recover

STAGES = [
    "NEW", "RESEARCH", "EDITORIAL_APPROVAL", "WRITING", "EDITING",
    "FACT_CHECK", "SEO_REVIEW", "FINAL_APPROVAL", "PUBLISHING",
    "QA_VERIFICATION", "COMPLETED", "FAILED", "INTERRUPTED",
]
APPROVALS = ("pending", "approved", "rejected")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def now() -> float:
    return time.time()


def log_event(conn: sqlite3.Connection, task_id: str, event: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO events(ts, task_id, event, detail) VALUES (?,?,?,?)",
        (now(), task_id, event, detail),
    )


def stage_ok(stage: str) -> bool:
    return stage in STAGES


def cmd_init(conn: sqlite3.Connection, args) -> int:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,              -- article id (e.g. 2000012 or 2999999 test)
            topic TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            stage TEXT NOT NULL DEFAULT 'NEW',
            assigned_agent TEXT DEFAULT '',
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL,
            revision_count INTEGER NOT NULL DEFAULT 0,
            error_count INTEGER NOT NULL DEFAULT 0,
            approval TEXT NOT NULL DEFAULT 'pending',   -- pending|approved|rejected
            research_file TEXT DEFAULT '',
            article_file TEXT DEFAULT '',
            publish_url TEXT DEFAULT '',
            qa_status TEXT DEFAULT '',
            last_error TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS slots (
            agent TEXT NOT NULL,
            task_id TEXT NOT NULL,
            acquired_at REAL NOT NULL,
            heartbeat REAL NOT NULL,
            pid INTEGER NOT NULL,
            emergency INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (agent, task_id)
        );
        CREATE TABLE IF NOT EXISTS queue (
            agent TEXT NOT NULL,
            task_id TEXT NOT NULL,
            enqueued_at REAL NOT NULL,
            PRIMARY KEY (agent, task_id)
        );
        CREATE TABLE IF NOT EXISTS file_locks (
            task_id TEXT NOT NULL,
            owner TEXT NOT NULL,
            acquired_at REAL NOT NULL,
            PRIMARY KEY (task_id)
        );
        CREATE TABLE IF NOT EXISTS events (
            ts REAL NOT NULL,
            task_id TEXT,
            event TEXT NOT NULL,
            detail TEXT DEFAULT ''
        );
        """
    )
    conn.commit()
    print(f"initialized: {DB_PATH}")
    return 0


def _get_task(conn, task_id):
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        print(f"ERROR: task {task_id} not found", file=sys.stderr)
        sys.exit(2)
    return row


def _require_slot(conn, agent: str, task_id: str) -> None:
    """Guard: mutating a task (except create/queue) requires holding its slot."""
    row = conn.execute(
        "SELECT 1 FROM slots WHERE agent=? AND task_id=?", (agent, task_id)
    ).fetchone()
    if not row:
        print(
            f"ERROR: agent {agent} holds no slot for {task_id}; "
            "run 'acquire' first (concurrency policy)",
            file=sys.stderr,
        )
        sys.exit(3)


def cmd_create_task(conn, args) -> int:
    t = now()
    conn.execute(
        """INSERT INTO tasks
           (id, topic, title, stage, created_at, updated_at)
           VALUES (?,?,?,?,?,?)""",
        (args.id, args.topic, args.title, "NEW", t, t),
    )
    log_event(conn, args.id, "task_created", f"topic={args.topic} title={args.title}")
    conn.commit()
    print(f"task {args.id} created (stage NEW)")
    return 0


def cmd_set_stage(conn, args) -> int:
    if not stage_ok(args.stage):
        print(f"ERROR: unknown stage {args.stage}", file=sys.stderr)
        return 2
    _require_slot(conn, args.agent, args.id)
    row = _get_task(conn, args.id)
    # transition validation: forward, or return to an earlier stage (rework),
    # never skip more than one stage backwards silently
    old_idx, new_idx = STAGES.index(row["stage"]), STAGES.index(args.stage)
    if new_idx - old_idx > 1 and args.stage != "FAILED":
        print(f"ERROR: illegal stage jump {row['stage']} -> {args.stage}", file=sys.stderr)
        return 4
    conn.execute(
        "UPDATE tasks SET stage=?, assigned_agent=?, updated_at=? WHERE id=?",
        (args.stage, args.agent, now(), args.id),
    )
    log_event(conn, args.id, "stage", f"{row['stage']} -> {args.stage} (by {args.agent})")
    conn.commit()
    print(f"{args.id}: {row['stage']} -> {args.stage}")
    return 0


def cmd_approve(conn, args) -> int:
    if args.approval not in APPROVALS:
        print(f"ERROR: approval must be one of {APPROVALS}", file=sys.stderr)
        return 2
    token = os.environ.get("EDITORIAL_HUMAN_TOKEN", "")
    if not token or token != os.environ.get("EDITORIAL_HUMAN_EXPECTED", ""):
        print(
            "ERROR: approval is a human gate. Set EDITORIAL_HUMAN_TOKEN env var "
            "(known only to the operator) to approve. Agents must not approve.",
            file=sys.stderr,
        )
        return 9
    conn.execute(
        "UPDATE tasks SET approval=?, updated_at=? WHERE id=?",
        (args.approval, now(), args.id),
    )
    log_event(conn, args.id, "approval", args.approval + " [human-token]")
    conn.commit()
    print(f"{args.id}: approval={args.approval}")
    return 0


def cmd_record_error(conn, args) -> int:
    conn.execute(
        """UPDATE tasks SET error_count=error_count+1, last_error=?,
           updated_at=? WHERE id=?""",
        (args.message, now(), args.id),
    )
    log_event(conn, args.id, "error", args.message)
    conn.commit()
    print(f"{args.id}: error recorded (#)")
    return 0


def cmd_show(conn, args) -> int:
    row = _get_task(conn, args.id)
    print(json.dumps(dict(row), indent=2, ensure_ascii=False))
    return 0


def cmd_list(conn, args) -> int:
    q = "SELECT id,stage,assigned_agent,approval,revision_count,error_count,updated_at FROM tasks"
    params = ()
    if args.stage:
        q += " WHERE stage=?"
        params = (args.stage,)
    for r in conn.execute(q + " ORDER BY id", params):
        print(json.dumps(dict(r), ensure_ascii=False))
    return 0


def _stale_cutoff() -> float:
    return now() - HEARTBEAT_TIMEOUT


def cmd_acquire(conn, args) -> int:
    t = now()
    # free stale slots first (crashed agent heartbeat expiry)
    stale = conn.execute(
        "DELETE FROM slots WHERE heartbeat < ? AND (agent<>? OR task_id<>?) RETURNING agent",
        (_stale_cutoff(), args.agent, args.id),
    )
    freed = [r[0] for r in stale.fetchall()]
    if freed:
        log_event(conn, args.id, "slots_recovered", f"stale: {freed}")
    active = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    is_emergency = bool(args.emergency)
    if active >= MAX_TOTAL:
        print(f"DENIED: slot ceiling {MAX_TOTAL} reached ({active} active)", file=sys.stderr)
        return 5
    if active >= MAX_ACTIVE and not is_emergency:
        print(
            f"QUEUED: active={active} >= MAX_ACTIVE={MAX_ACTIVE}; "
            "run 'queue' then wait for 'recover'",
            file=sys.stderr,
        )
        return 6
    try:
        conn.execute(
            "INSERT INTO slots(agent,task_id,acquired_at,heartbeat,pid,emergency) VALUES (?,?,?,?,?,?)",
            (args.agent, args.id, t, t, os.getpid(), 1 if is_emergency else 0),
        )
    except sqlite3.IntegrityError:
        print(f"DENIED: agent {args.agent} already holds a slot for {args.id}", file=sys.stderr)
        return 7
    conn.execute("DELETE FROM queue WHERE task_id=?", (args.id,))
    _get_task(conn, args.id)
    conn.execute("UPDATE tasks SET assigned_agent=?, updated_at=? WHERE id=?", (args.agent, t, args.id))
    log_event(conn, args.id, "slot_acquired", f"agent={args.agent} emergency={is_emergency} active={active+1}")
    conn.commit()
    print(f"ACQUIRED: {args.agent} -> {args.id} (active={active+1}/{MAX_TOTAL}, emergency={is_emergency})")
    return 0


def cmd_heartbeat(conn, args) -> int:
    _require_slot(conn, args.agent, args.id)
    conn.execute("UPDATE slots SET heartbeat=? WHERE agent=? AND task_id=?",
                 (now(), args.agent, args.id))
    conn.commit()
    print(f"HEARTBEAT: {args.agent} @ {args.id}")
    return 0


def cmd_release(conn, args) -> int:
    cur = conn.execute("DELETE FROM slots WHERE agent=? AND task_id=?",
                       (args.agent, args.id))
    conn.commit()
    print(f"RELEASED: {args.agent} @@ {args.id} ({cur.rowcount} slot freed)")
    return 0


def cmd_queue(conn, args) -> int:
    _get_task(conn, args.id)
    try:
        conn.execute("INSERT INTO queue(agent,task_id,enqueued_at) VALUES (?,?,?)",
                     (args.agent, args.id, now()))
    except sqlite3.IntegrityError:
        pass  # already queued
    log_event(conn, args.id, "queued", f"agent={args.agent}")
    conn.commit()
    print(f"QUEUED: {args.agent} -> {args.id}")
    return 0


def cmd_recover(conn, args) -> int:
    freed = conn.execute("DELETE FROM slots WHERE heartbeat < ? RETURNING agent, task_id",
                         (_stale_cutoff(),)).fetchall()
    revived = []
    for row in conn.execute("SELECT agent, task_id FROM queue ORDER BY enqueued_at"):
        agent, tid = row[0], row[1]
        active = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
        if active >= MAX_ACTIVE:
            break
        try:
            conn.execute(
                "INSERT INTO slots(agent,task_id,acquired_at,heartbeat,pid,emergency) VALUES (?,?,?,?,?,0)",
                (agent, tid, now(), now(), os.getpid()),
            )
            revived.append((agent, tid))
        except sqlite3.IntegrityError:
            continue
    for agent, tid in revived:
        conn.execute("DELETE FROM queue WHERE task_id=?", (tid,))
        log_event(conn, tid, "queue_revived", f"agent={agent}")
    if freed:
        log_event(conn, None, "slots_recovered", f"stale: {[r[0] for r in freed]}")
    conn.commit()
    print(f"RECOVER: freed {len(freed)} stale slot(s), revived {len(revived)} queued task(s)")
    for agent, tid in revived:
        print(f"  revived: {agent} -> {tid}")
    return 0


def cmd_slots(conn, args) -> int:
    for r in conn.execute("SELECT * FROM slots ORDER BY acquired_at"):
        age = int(now() - r["acquired_at"])
        hb = int(now() - r["heartbeat"])
        print(f"{r['agent']:16} task={r['task_id']:10} age={age}s hb={hb}s "
              f"pid={r['pid']} emergency={r['emergency']}")
    if conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0] == 0:
        print("(no active slots)")
    return 0


def cmd_events(conn, args) -> int:
    q = "SELECT ts,task_id,event,detail FROM events"
    if args.tail:
        q += f" ORDER BY ts DESC LIMIT {int(args.tail)}"
        rows = list(conn.execute(q))
    else:
        rows = list(conn.execute(q + " ORDER BY ts"))
    for r in rows:
        t = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["ts"]))
        print(f"{t} [{r['task_id'] or '-'}] {r['event']}: {r['detail']}")
    return 0


def cmd_file_lock(conn, args) -> int:
    try:
        conn.execute("INSERT INTO file_locks(task_id,owner,acquired_at) VALUES (?,?,?)",
                     (args.id, args.owner, now()))
        conn.commit()
        print(f"FILE-LOCK: {args.id} held by {args.owner}")
        return 0
    except sqlite3.IntegrityError:
        row = conn.execute("SELECT owner FROM file_locks WHERE task_id=?", (args.id,)).fetchone()
        print(f"DENIED: file lock on {args.id} held by {row['owner']}", file=sys.stderr)
        return 8


def cmd_file_unlock(conn, args) -> int:
    cur = conn.execute("DELETE FROM file_locks WHERE task_id=? AND owner=?",
                       (args.id, args.owner))
    conn.commit()
    print(f"FILE-UNLOCK: {args.id} by {args.owner} ({cur.rowcount} released)")
    return 0


def cmd_status(conn, args) -> int:
    active = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    queued = conn.execute("SELECT COUNT(*) FROM queue").fetchone()[0]
    print(f"SLOTS: {active} / {MAX_TOTAL} (normal limit {MAX_ACTIVE}, reserved 1)")
    print("ACTIVE:")
    for r in conn.execute("SELECT * FROM slots ORDER BY acquired_at"):
        print(f"  - {r['agent']}: task {r['task_id']}"
              + (" [EMERGENCY]" if r["emergency"] else ""))
    print("QUEUED:")
    for r in conn.execute("SELECT * FROM queue ORDER BY enqueued_at"):
        print(f"  - {r['agent']}: task {r['task_id']}")
    if queued == 0:
        print("  (none)")
    print("ARTICLES:")
    for r in conn.execute(
        """SELECT id,stage,assigned_agent,approval,revision_count,error_count,qa_status,publish_url
           FROM tasks ORDER BY id"""
    ):
        print(f"  - {r['id']}: stage={r['stage']} agent={r['assigned_agent'] or '-'} "
              f"approval={r['approval']} rev={r['revision_count']} err={r['error_count']} "
              f"qa={r['qa_status'] or '-'} url={r['publish_url'] or '-'}")
    print("RECENT EVENTS:")
    for r in conn.execute("SELECT ts,task_id,event,detail FROM events ORDER BY ts DESC LIMIT 10"):
        t = time.strftime("%H:%M:%S", time.localtime(r["ts"]))
        print(f"  {t} [{r['task_id'] or '-'}] {r['event']}: {r['detail']}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init")
    sp = sub.add_parser("create-task")
    sp.add_argument("--id", required=True)
    sp.add_argument("--topic", required=True)
    sp.add_argument("--title", default="")
    sp = sub.add_parser("set-stage")
    sp.add_argument("--id", required=True)
    sp.add_argument("--stage", required=True)
    sp.add_argument("--agent", required=True)
    sp = sub.add_parser("approve")
    sp.add_argument("--id", required=True)
    sp.add_argument("--approval", required=True)
    sp = sub.add_parser("record-error")
    sp.add_argument("--id", required=True)
    sp.add_argument("--message", required=True)
    sp = sub.add_parser("show")
    sp.add_argument("--id", required=True)
    sp = sub.add_parser("list")
    sp.add_argument("--stage")
    sp = sub.add_parser("acquire")
    sp.add_argument("--agent", required=True)
    sp.add_argument("--id", required=True)
    sp.add_argument("--emergency", action="store_true")
    sp = sub.add_parser("heartbeat")
    sp.add_argument("--agent", required=True)
    sp.add_argument("--id", required=True)
    sp = sub.add_parser("release")
    sp.add_argument("--agent", required=True)
    sp.add_argument("--id", required=True)
    sp = sub.add_parser("queue")
    sp.add_argument("--agent", required=True)
    sp.add_argument("--id", required=True)
    sp = sub.add_parser("recover")
    sp = sub.add_parser("slots")
    sp = sub.add_parser("events")
    sp.add_argument("--tail", type=int)
    sp = sub.add_parser("file-lock")
    sp.add_argument("--id", required=True)
    sp.add_argument("--owner", required=True)
    sp = sub.add_parser("file-unlock")
    sp.add_argument("--id", required=True)
    sp.add_argument("--owner", required=True)
    sub.add_parser("status")

    args = p.parse_args()
    conn = connect()
    try:
        handler_name = "cmd_" + args.cmd.replace("-", "_")
        rc = globals()[handler_name](conn, args)
    finally:
        conn.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
