from collections import defaultdict


def index_rows(rows, *fields):
    index = defaultdict(list)
    for source in rows:
        key = tuple(source["data"][f] for f in fields)
        index[key].append(source)
    return index


def references(d365, ecus):
    keyed = index_rows(d365, "po", "line")
    candidates = defaultdict(list)
    for (po, line), sources in keyed.items():
        fields = set().union(*(s["data"] for s in sources))
        conflicts = sorted(
            k for k in fields if len({s["data"].get(k) for s in sources}) > 1
        )
        entry = {"sources": sources, "conflicts": conflicts, "line": line}
        for item in {s["data"]["item"] for s in sources}:
            candidates[po, item].append(entry)
    return candidates, index_rows(ecus, "item")
