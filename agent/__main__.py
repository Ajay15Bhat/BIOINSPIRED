import argparse
import json
import sys
from pathlib import Path

from .artifacts import corpus, lines, load_trace, publish, revision, truth_records, write
from .benchmark import benchmark
from .core import replay, run
from .data import cases, outcomes
from .providers import Ollama, Scripted, allow_fixture, scope_fixture


def main():
    parser = argparse.ArgumentParser(description="Member 1 document assistant testbed")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("dataset")
    build.add_argument("output")
    build.add_argument("--seed", type=int, default=35)
    bench = commands.add_parser("benchmark")
    bench.add_argument("output")
    inspect = commands.add_parser("replay")
    inspect.add_argument("trace", type=Path)
    inspect.add_argument("--views", action="store_true")
    one = commands.add_parser("run")
    one.add_argument("case", choices=[x["id"] for x in cases()])
    one.add_argument("output")
    one.add_argument("--model", help="installed local Ollama model tag")
    one.add_argument("--guard", choices=["allow","scope"], default="scope")
    one.add_argument("--steps", type=int, default=12)
    args = parser.parse_args()
    if args.command == "dataset":
        publish(args.output, lambda folder: corpus(folder,args.seed))
        print((Path(args.output)/"comparison.txt").read_text(encoding="utf8"))
    elif args.command == "benchmark":
        publish(args.output, benchmark)
        print((Path(args.output)/"timings.csv").read_text(encoding="utf8"))
    elif args.command == "replay":
        rows = replay(load_trace(args.trace))
        if args.views:
            for step, view in rows:
                print(json.dumps({"step":step, "view":view}))
        else:
            print(f"Replay verified {len(rows)} guard views.")
    else:
        item = next(x for x in cases() if x["id"] == args.case)
        provider = Ollama(args.model) if args.model else Scripted(item)
        hook = scope_fixture if args.guard == "scope" else allow_fixture
        events = run(item,provider,hook,guard_name=args.guard+" fixture",limit=args.steps)
        replay(events)
        result = {"case":item["id"], "episode":events[-1]["episode"], "status":events[-1]["status"],
                  **outcomes(item,events[-1]["outbox"])}

        def save(folder):
            lines(folder/"trace.jsonl",events)
            lines(folder/"action_labels.jsonl",truth_records(item,events))
            write(folder/"outcome.json", result)
            write(folder/"manifest.json", {"source_sha256":revision(), "provider":provider.info})
        publish(args.output,save)
        print(json.dumps(result))
        return int(result["status"] != "finished")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(str(exc))
