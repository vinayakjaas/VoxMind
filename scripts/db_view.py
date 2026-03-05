#!/usr/bin/env python3
"""
Chordy - Quick DB Viewer
Run from the chordy/backend directory: python ../scripts/db_view.py
"""

import sqlite3
import sys
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "backend", "chordy_dev.db")
DB_PATH = os.path.abspath(DB_PATH)

if not os.path.exists(DB_PATH):
    print(f"❌ Database not found at {DB_PATH}")
    print("   Make sure the server has been run at least once.")
    sys.exit(1)

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row


def separator(title=""):
    print(f"\n{'═'*60}")
    if title:
        print(f"  {title}")
        print(f"{'═'*60}")


def show_table(table_name, limit=10):
    cursor = conn.cursor()
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    total = cursor.fetchone()[0]

    separator(f"📋 {table_name.upper()}  ({total} total rows)")

    if total == 0:
        print("  (empty)")
        return

    cursor.execute(f"SELECT * FROM {table_name} ORDER BY rowid DESC LIMIT {limit}")
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]

    # Print header
    print("  " + " | ".join(f"{c[:20]:<20}" for c in cols))
    print("  " + "-" * (23 * len(cols)))

    for row in rows:
        values = []
        for v in row:
            if v is None:
                s = "NULL"
            elif isinstance(v, str) and len(v) > 20:
                s = v[:18] + ".."
            else:
                s = str(v)
            values.append(f"{s[:20]:<20}")
        print("  " + " | ".join(values))


def show_conversations_detail():
    separator("📝 CONVERSATIONS DETAIL")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM conversations ORDER BY created_at DESC LIMIT 5")
    rows = cursor.fetchall()

    for row in rows:
        r = dict(row)
        print(f"""
  ┌─ ID: {r['id']}
  │  Title    : {r['title']}
  │  File     : {r['audio_file_name']}
  │  Duration : {f"{r['duration']:.1f}s" if r['duration'] else 'pending'}
  │  Language : {r['language']}
  │  Speakers : {r['speakers_count']}
  │  Status   : {r['status']}
  │  Created  : {r['created_at']}
  └─ Error    : {r['error_message'] or 'none'}""")


def show_segments(conversation_id=None):
    separator("📝 TRANSCRIPT SEGMENTS (latest 10)")
    cursor = conn.cursor()

    if conversation_id:
        cursor.execute(
            "SELECT * FROM segments WHERE conversation_id = ? ORDER BY start_time LIMIT 20",
            (conversation_id,)
        )
    else:
        cursor.execute("SELECT * FROM segments ORDER BY created_at DESC LIMIT 10")

    rows = cursor.fetchall()
    if not rows:
        print("  (no segments yet)")
        return

    for row in rows:
        r = dict(row)
        print(f"  [{r['start_time']:.1f}s → {r['end_time']:.1f}s] {r['speaker_label']}: {r['text'][:80]}")


def show_analysis():
    separator("🧠 ANALYSIS RESULTS")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM analysis_results ORDER BY created_at DESC LIMIT 3")
    rows = cursor.fetchall()

    if not rows:
        print("  (no analysis yet)")
        return

    for row in rows:
        r = dict(row)
        print(f"""
  ┌─ Conversation: {r['conversation_id']}
  │  Model       : {r['model_used']}
  │  Time        : {f"{r['processing_time_sec']:.1f}s" if r['processing_time_sec'] else 'N/A'}
  │  Summary     : {(r['summary'] or 'N/A')[:100]}
  └─ Topics      : {r['topics']}""")


if __name__ == "__main__":
    print(f"🗄  Chordy Database Viewer")
    print(f"   File: {DB_PATH}")

    # Summary
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cursor.fetchall()]

    separator("📊 DATABASE SUMMARY")
    for t in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {t}")
        print(f"  {t:<25} : {cursor.fetchone()[0]} rows")

    # Detail views
    show_conversations_detail()
    show_segments()
    show_analysis()

    separator()
    print("\n💡 Tips:")
    print("  • Use DBeaver (open) → New Connection → SQLite → paste the path above")
    print("  • Or: sqlite3 backend/chordy_dev.db  (interactive terminal)")
    print("  • Or: GET http://localhost:8000/api/conversations  (API view)\n")

    conn.close()
