"""Plan version transitions without contacting any deployment system."""
from graphlib import TopologicalSorter, CycleError
from itertools import product

from contract_model import contract, incompatible

VERSIONS = ("old", "new")


def model(raw):
    if not isinstance(raw, dict) or raw.keys() != {"services", "links", "requires", "rollout"}:
        raise ValueError("expected exactly services, links, requires, rollout")
    names = raw["services"]
    if not isinstance(names, list) or not names or any(not isinstance(name, str) or not name for name in names):
        raise ValueError("services must list nonempty names")
    if len(set(names)) != len(names):
        raise ValueError("service names must not repeat")
    services = set(names)
    if not isinstance(raw["links"], list) or not raw["links"]:
        raise ValueError("links must be a nonempty list")
    links = {}
    for item in raw["links"]:
        if not isinstance(item, dict) or item.keys() != {"producer", "consumer", "emit", "read"}:
            raise ValueError("each link needs producer, consumer, emit, and read")
        producer, consumer = item["producer"], item["consumer"]
        if producer not in services or consumer not in services or producer == consumer:
            raise ValueError("each link needs distinct declared endpoints")
        if (producer, consumer) in links:
            raise ValueError("duplicate producer/consumer link")
        for side in ("emit", "read"):
            if not isinstance(item[side], dict) or set(item[side]) != set(VERSIONS):
                raise ValueError("each emit/read declaration must have old and new entries")
        links[producer, consumer] = [
            {"producer_version": left, "consumer_version": right,
             "issues": incompatible(contract(item["emit"][left], consumer=False),
                                    contract(item["read"][right], consumer=True))}
            for left, right in product(VERSIONS, repeat=2)
        ]
    dependency = raw["requires"]
    if not isinstance(dependency, dict) or not dependency.keys() <= services:
        raise ValueError("requires keys must be declared services")
    graph = {}
    for node in sorted(services):
        incoming = dependency.get(node, [])
        if not isinstance(incoming, list) or any(not isinstance(x, str) or x not in services for x in incoming):
            raise ValueError("requires values must list declared services")
        graph[node] = tuple(sorted(set(incoming)))
    explicit = raw["rollout"]
    if explicit is not None and (not isinstance(explicit, list) or len(explicit) != len(services)
                                 or set(explicit) != services):
        raise ValueError("rollout must be null (automatic order) or a permutation of services")
    return graph, links, explicit


def dry_run(raw):
    graph, links, explicit = model(raw)
    edges = sorted(links)
    matrix = [{"producer": p, "consumer": c, "pairs": links[p, c]} for p, c in edges]

    def check(live):
        return [{"producer": p, "consumer": c, **entry} for p, c in edges for entry in links[p, c]
                if entry["producer_version"] in live[p] and entry["consumer_version"] in live[c]
                and entry["issues"]]

    report = {"status": "blocked", "order": [], "matrix": matrix, "preflight": [],
              "baseline_issues": [], "final_issues": [], "steps": []}
    try:
        order = list(TopologicalSorter(graph).static_order()) if explicit is None else explicit
        if explicit is not None:
            tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        report["preflight"] = [{"reason": "dependency_cycle", "cycle": exc.args[1]}]
        return report

    report["order"] = order
    positions = {name: i for i, name in enumerate(order)}
    for name in order:
        for dep in graph[name]:
            if positions[dep] >= positions[name]:
                report["preflight"].append({"reason": "dependency_not_first", "service": name, "requires": dep})
    if report["preflight"]:
        return report

    live = {name: {"old"} for name in graph}
    report["baseline_issues"] = check(live)
    for name in order:
        live[name] = {"old", "new"}
        report["steps"].append({"service": name, "live_versions": {n: sorted(v) for n, v in live.items()},
                                "issues": check(live)})
        live[name] = {"new"}
    report["final_issues"] = check(live)
    if not (report["baseline_issues"] or report["final_issues"] or any(s["issues"] for s in report["steps"])):
        report["status"] = "safe"
    return report
