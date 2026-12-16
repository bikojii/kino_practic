"""Build the two schedules from a single validated data set."""
import argparse
import re
import shutil
import sqlite3
import subprocess
from contextlib import closing
from datetime import date
from pathlib import Path

from planner import plan, read_rows, write_csv

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
FIELDS = {
    "cinemas": "id,name", "halls": "id,cinema,capacity,stereo",
    "films": "id,title,duration,format", "requests": "id,cinema,film,day,start,demand",
}


def load(folder):
    data = {}
    for kind, header in FIELDS.items():
        lines = (folder / (kind + ".csv")).read_text(encoding="utf-8").splitlines()
        if not lines or lines[0] != header or len(lines) < 2:
            raise ValueError(f"{kind}: check header and rows")
        seen = set()
        for i, line in enumerate(lines[1:], 2):
            cells = line.split(",")
            if ('"' in line or len(cells) != len(header.split(","))
                    or not all(c.strip() == c and c for c in cells)
                    or not re.fullmatch("[A-Z0-9]+", cells[0]) or cells[0] in seen):
                raise ValueError(f"{kind}: invalid row {i}")
            seen.add(cells[0])
        data[kind] = read_rows(folder, kind)
        for row in data[kind]:
            for key in ("capacity", "duration", "start", "demand", "stereo"):
                if key in row and not re.fullmatch("[0-9]{1,9}", row[key]):
                    raise ValueError(f"{kind}: invalid {key}")
            if row.get("stereo", "0") not in ("0", "1"):
                raise ValueError("invalid stereo flag")
            if "day" in row and date.fromisoformat(row["day"]).isoformat() != row["day"]:
                raise ValueError("invalid day")
    return data


def prepare(db, data):
    db.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
    for name, rows in data.items():
        for i, row in enumerate(rows, 1):
            values = list(row.values())
            if name == "requests":
                values.append(i)
            marks = ",".join("?" for _ in values)
            db.execute(f"INSERT INTO {name[:-1]} VALUES ({marks})", values)


def save(db, engine, rows):
    db.executemany("INSERT INTO decision VALUES (?,?,?,?,?,?)",
                   ((engine, key, status, hall or None, end or None, free or None)
                    for key, status, hall, end, free in rows))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--python-only", action="store_true")
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    data = load(args.data)
    BUILD.mkdir(exist_ok=True)
    with closing(sqlite3.connect(":memory:")) as db, db:
        prepare(db, data)
        films = {film["id"]: film for film in data["films"]}
        decisions = plan(data["halls"], films, data["requests"])
        py_file = BUILD / "python.csv"
        write_csv(py_file, decisions)
        save(db, "python", decisions)
        if not args.python_only:
            java_file = BUILD / "java.csv"
            if not shutil.which("javac") or not shutil.which("java"):
                raise SystemExit("Install JDK 17+ or run with --python-only")
            subprocess.run([shutil.which("javac"), "--release", "17", "-encoding", "UTF-8", "-d",
                            BUILD, ROOT / "java/Main.java"], check=True)
            subprocess.run([shutil.which("java"), "-cp", BUILD, "Main", args.data, java_file], check=True)
            if java_file.read_bytes() != py_file.read_bytes():
                raise RuntimeError("Schedules differ. Check build/*.csv")
            save(db, "java", (r.values() for r in read_rows(BUILD, "java")))
            print(f"Identical decisions: {len(decisions)}")
        print(*db.execute("SELECT engine,status,count(*) FROM decision "
                          "GROUP BY engine,status ORDER BY engine,status"), sep="\n")
        db.commit()
        with closing(sqlite3.connect(BUILD / "cinema.db")) as target:
            db.backup(target)


if __name__ == "__main__":
    main()
