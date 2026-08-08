"""Rotate workshop participants between small groups with few repeat pairs."""
from __future__ import annotations
import argparse
from collections import Counter
from html import escape
from itertools import combinations
import json
from pathlib import Path
from random import Random
import sys


def validate(people, size, rounds, attempts):
    if not 2 <= len(people) <= 100:
        raise ValueError("Нужно от 2 до 100 участников")
    if len({p.casefold() for p in people}) != len(people):
        raise ValueError("Добавьте уникальную метку к совпадающим именам")
    if any(not p.strip() or len(p) > 80 or not p.isprintable() for p in people):
        raise ValueError("Проверьте подписи участников, до 80 печатных символов")
    if not 2 <= size <= 20 or not 1 <= rounds <= 20 or not 1 <= attempts <= 100:
        raise ValueError("Проверьте размер группы, число раундов и попыток")


def sizes(n, size):
    groups = (n + size - 1) // size
    small, extra = divmod(n, groups)
    return [small + int(i < extra) for i in range(groups)]


def plan(people, size, rounds, seed=42, attempts=16):
    """Scores use the existing count of each pair. All identifiers are indices."""
    validate(people, size, rounds, attempts)
    n = len(people)
    rng = Random(seed)
    meetings = [[0] * n for _ in range(n)]
    exposure = [0] * n
    schedule = []
    capacities = sizes(n, size)
    for _ in range(rounds):
        best = None
        for _ in range(attempts):
            waiting = list(range(n))
            rng.shuffle(waiting)
            groups = []
            repeat_count = penalty = 0
            next_exposure = exposure[:]
            # Seat the least exposed participants in the bigger groups first.
            for capacity in capacities:
                group = []
                while len(group) < capacity:
                    def score(index):
                        prior = [meetings[index][other] for other in group]
                        return (sum(v > 0 for v in prior), sum(v*v for v in prior), exposure[index])
                    member = min(waiting, key=score)
                    repeats, cost, _ = score(member)
                    repeat_count += repeats
                    penalty += cost
                    next_exposure[member] += capacity - 1
                    waiting.remove(member)
                    group.append(member)
                groups.append(sorted(group))
            scorecard = (repeat_count, penalty, sum(x*x for x in next_exposure))
            if best is None or scorecard < best[0]:
                best = (scorecard, groups, next_exposure)
            if repeat_count == 0 and max(next_exposure) - min(next_exposure) <= 1:
                break
        _, groups, exposure = best
        for group in groups:
            for i, j in combinations(group, 2):
                meetings[i][j] += 1
                meetings[j][i] += 1
        schedule.append([[people[i] for i in group] for group in groups])

    counts = Counter(meetings[i][j] for i, j in combinations(range(n), 2))
    unique = sum(c for k, c in counts.items() if k)
    repeats = sum((k-1) * c for k, c in counts.items() if k > 1)
    return {"rounds": schedule, "sizes": capacities, "seed": seed, "attempts": attempts,
            "unique_pairs": unique, "repeats": repeats, "max_meetings": max(counts),
            "contacts": {people[i]: sum(k > 0 for k in row) for i, row in enumerate(meetings)}}


def render(result):
    blocks = []
    for number, groups in enumerate(result["rounds"], 1):
        cards = []
        for table, names in enumerate(groups, 1):
            occupants = "".join("<li>" + escape(n) + "</li>" for n in names)
            cards.append(f"<article><b>Стол {table:02}</b><ul>{occupants}</ul></article>")
        blocks.append(f'<section><h2>Раунд {number:02}</h2><div>{"".join(cards)}</div></section>')
    style = Path(__file__).with_name("seats.css").read_text(encoding="utf-8")
    return f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Matrix Seats · Группы по раундам</title><style>{style}</style>
<main><header>MATRIX SEATS <span>Участников · {len(result["contacts"])}</span></header>
<h1>За каким я столом?</h1>
<p>Разных пар · {result["unique_pairs"]} &nbsp; / &nbsp; Повторных встреч · {result["repeats"]}</p>
{''.join(blocks)}</main></html>"""


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--size", type=int, default=4, help="Максимум участников у стола")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--attempts", type=int, default=16, help="Вариантов за раунд, 1–100")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--html", type=Path)
    p.add_argument("--json", type=Path)
    args = p.parse_args(argv)
    try:
        names = [line.strip() for line in args.file.read_text(encoding="utf-8-sig").splitlines()
                 if line.strip()]
        result = plan(names, args.size, args.rounds, args.seed, args.attempts)
        paths = [p.resolve() for p in (args.file, args.html, args.json) if p]
        if len(set(paths)) != len(paths):
            raise ValueError("Входной файл и отчёты должны иметь разные пути")
        if args.html:
            args.html.write_text(render(result) + "\n", encoding="utf-8")
        if args.json:
            args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f'Разных пар: {result["unique_pairs"]} · повторных встреч: {result["repeats"]}')
        for i, groups in enumerate(result["rounds"], 1):
            print(f"Раунд {i}")
            for j, group in enumerate(groups, 1):
                print(f"  {j:02} · " + ", ".join(group))
        return 0
    except (OSError, ValueError) as exc:
        print(f"matrix-seats: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
