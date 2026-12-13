"""Copy waitlist emails from an old SQLite file into Supabase.

Usage (from backend/, with SUPABASE_URL and SUPABASE_SERVICE_KEY in .env):
    python scripts/migrate_waitlist.py nivaya.db            # copy
    python scripts/migrate_waitlist.py nivaya.db --dry-run  # just count

Safe to run more than once: emails already in Supabase are skipped.
"""
import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import db  # noqa: E402

BATCH = 500


def read_sqlite(path):
    conn = sqlite3.connect(path)
    try:
        rows = conn.execute("SELECT email, created_at FROM waitlist ORDER BY id").fetchall()
    finally:
        conn.close()
    return [{"email": e.strip().lower(), "created_at": c, "source": "sqlite-migration"} for e, c in rows if e]


def push(store, rows):
    for i in range(0, len(rows), BATCH):
        resp = store._call(
            "POST", "waitlist?on_conflict=email", json=rows[i:i + BATCH],
            headers=store._headers("resolution=ignore-duplicates,return=minimal"),
        )
        if resp.status_code not in (200, 201, 204):
            raise db.StoreError(f"batch {i // BATCH} failed: HTTP {resp.status_code} {resp.text[:200]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sqlite_path")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not Path(args.sqlite_path).exists():
        print(f"No such file: {args.sqlite_path}", file=sys.stderr)
        return 1
    rows = read_sqlite(args.sqlite_path)
    print(f"Found {len(rows)} waitlist emails in {args.sqlite_path}")
    if args.dry_run or not rows:
        return 0
    if not config.supabase_configured():
        print("Set SUPABASE_URL and SUPABASE_SERVICE_KEY in backend/.env first.", file=sys.stderr)
        return 1
    push(db.SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY), rows)
    print("Done. Duplicates were skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
