"""Command line entry point for the fixed-deadline index and evidence workflows."""

import argparse
from dataclasses import asdict
import json
import sys

from .fixtures import demo_graph, demo_metadata
from .graph import Arc, Batch
from .index import Index
from .schema import ResourceLimit, load_index, pack_graph, pack_index, parse_batch, parse_graph, read, write


def _parser():
    parser = argparse.ArgumentParser(prog="dart-ev", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Run the offline example and optionally write its graph")
    demo.add_argument("--graph-out")
    validate = commands.add_parser("validate", help="Validate a graph")
    validate.add_argument("graph")
    build = commands.add_parser("build-index", help="Build and serialize the index")
    build.add_argument("graph")
    build.add_argument("output")
    build.add_argument("--k", type=int, default=2)
    query = commands.add_parser("query", help="Query the serialized index")
    query.add_argument("index")
    query.add_argument("state", type=int)
    query.add_argument("battery_wh", type=int)
    query.add_argument("--expect-graph")
    repair = commands.add_parser("apply-updates", help="Apply a transactional batch")
    repair.add_argument("index")
    repair.add_argument("batch")
    repair.add_argument("output")
    for name, help_text in (
        ("benchmark", "Run the frozen computational panel"),
        ("simulate", "Run the Casablanca experiment"),
        ("report", "Regenerate final tables and plots"),
        ("reproduce", "Audit compact results and regenerate displays"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--root", default=".")
        if name in {"benchmark", "simulate", "reproduce"}:
            command.add_argument("--config", default="configs/experiment.yaml")
        if name in {"benchmark", "simulate"}:
            command.add_argument("--output", default="results/final", help="Unsealed workspace output directory")
    return parser


def run(args):
    command = args.command
    if command == "demo":
        graph = demo_graph()
        if args.graph_out:
            write(args.graph_out, pack_graph(graph, demo_metadata()))
        index = Index(graph, 2)
        before = index.query(0, 12)
        stats = index.apply(Batch(upsert=(Arc(1, 1, 2, (8,)),)))
        return {"before": before, "after": index.query(0, 12), "repair": asdict(stats)}
    if command in {"validate", "build-index"}:
        graph, meta = parse_graph(read(args.graph))
        if command == "build-index":
            write(args.output, pack_index(Index(graph, args.k), meta))
        return {"status": "ok", "states": len(graph.states), "arcs": len(graph.arcs)}
    if command in {"query", "apply-updates"}:
        expected = getattr(args, "expect_graph", None)
        index, meta = load_index(read(args.index), read(expected) if expected else None)
        if command == "query":
            return index.query(args.state, args.battery_wh)
        stats = index.apply(parse_batch(read(args.batch)))
        write(args.output, pack_index(index, meta))
        return {"status": "ok", **asdict(stats)}
    if command == "benchmark":
        from .benchmark import run_panel

        return run_panel(args.root, args.config, args.output)
    if command == "simulate":
        from .casablanca import run_application

        return run_application(args.root, args.config, args.output)
    from .publication import report, reproduce

    return reproduce(args.root, args.config) if command == "reproduce" else report(args.root)


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        output = run(args)
    except (MemoryError, ResourceLimit) as error:
        print(json.dumps({"status": "resource_limit", "message": str(error)}), file=sys.stderr)
        return 3
    except (ValueError, TypeError, KeyError, OSError) as error:
        print(json.dumps({"status": "invalid_input", "message": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(output, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
