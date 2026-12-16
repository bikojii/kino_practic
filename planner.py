"""Procedural screening planner. Inputs are validated by run.py."""
import csv
from collections import defaultdict

OPEN, CLOSE, CLEANUP = 480, 1380, 15
HEADER = ("request", "status", "hall", "end", "free")


def read_rows(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


def overlaps(slots, start, free):
    return any(start < right and left < free for left, right in slots)


def choose(halls, slots, request, film, free):
    best = None
    suitable = False
    for hall in halls:
        if hall["cinema"] != request["cinema"]:
            continue
        if int(hall["capacity"]) < int(request["demand"]):
            continue
        if film["format"] == "3D" and hall["stereo"] == "0":
            continue
        suitable = True
        key = (hall["id"], request["day"])
        if overlaps(slots.get(key, ()), int(request["start"]), free):
            continue
        candidate = (int(hall["capacity"]), hall["id"])
        if best is None or candidate < best:
            best = candidate
    if best is None:
        return ("BUSY" if suitable else "UNSUITABLE"), ""
    return "OK", best[1]


def plan(halls, films, requests):
    slots = defaultdict(list)
    result = []
    for req in requests:
        film = films[req["film"]]
        start = int(req["start"])
        end = start + int(film["duration"])
        free = end + CLEANUP
        if start < OPEN or free > CLOSE:
            status, hall = "HOURS", ""
        else:
            status, hall = choose(halls, slots, req, film, free)
        if hall:
            slots[hall, req["day"]].append((start, free))
            result.append((req["id"], status, hall, end, free))
        else:
            result.append((req["id"], status, "", "", ""))
    return result


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as dst:
        writer = csv.writer(dst, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
