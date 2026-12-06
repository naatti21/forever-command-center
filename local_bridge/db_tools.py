"""Local command-line backup and offline rollback."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
from uuid import uuid4
from .anywhere_db import Database, SCHEMA_VERSION


def restore(database, backup, before):
    if Path(database).resolve() == Path(backup).resolve():
        raise ValueError("Backup must be a separate file.")
    with closing(sqlite3.connect(Path(backup).resolve().as_uri() + "?mode=ro", uri=True)) as source:
        if source.execute("PRAGMA quick_check").fetchone()[0] != "ok" or source.execute("PRAGMA user_version").fetchone()[0] not in (1, 2, SCHEMA_VERSION):
            raise ValueError("Invalid backup.")
        existing = Database(database)
        existing.backup(before)
        with closing(existing.connect()) as target:
            source.backup(target)
        recovered=Database(database)
        with recovered.transaction(write=True) as target:
            target.execute("UPDATE meta SET value=? WHERE name='generation'", (uuid4().hex,))
            target.execute("DELETE FROM operations")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    sub = parser.add_subparsers(dest="action",required=True)
    sub.add_parser("backup").add_argument("destination",type=Path)
    recover=sub.add_parser("restore")
    recover.add_argument("source",type=Path)
    recover.add_argument("--save-current-to",required=True,type=Path)
    args=parser.parse_args()
    if not args.database.is_file():
        parser.error("Database file does not exist.")
    if args.action=="backup":
        Database(args.database).backup(args.destination)
    else:
        restore(args.database,args.source,args.save_current_to)


if __name__=="__main__":
    main()
