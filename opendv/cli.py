"""
OpenDV-HCI CLI dispatcher.

Backs the installed ``opendv`` console script and ``python __main__.py`` /
``python .`` invocations from a repository checkout. Subcommands delegate to
the existing entry-point modules.

Subcommands
-----------
standardize  Single-study DV standardization (opendv.convert_dv)
batch        Batch standardization across multiple studies (opendv.run_batch_standardization)
analyze      Multi-study meta-analysis (opendv.analysis.multi_study_analysis)
validate     Schema validation (opendv.validate_schema)
check-mapping  Check a study mapping file against the schema (opendv.mapping_check)
check-data   Check a standardized batch for summary rows, mixed scales and unusual values (opendv.data_checks)
suggest      Suggest a mapping for one file with a local decision model (opendv.decision_mapping)
reference    What human studies found on a measure, sample planning, comparison (opendv.human_reference)
mcp          Serve the schema, the checks and the reference to LLM agents (opendv.mcp_server)
review       Review LLM and unmapped column mappings (opendv.mapping_review)
ui           Start the Streamlit interface (opendv/ui/app.py)
plugins      List installed plugins (opendv.plugins)
"""

from __future__ import annotations

import argparse
import functools
import sys

from opendv import __version__
from opendv._extras import install_hint

EXAMPLES = """\
examples:
  opendv standardize --help
  opendv batch --manifest sources_manifest.yaml
  opendv analyze --output-dir results/
  opendv validate schemas/standard_dv_mapping.yaml
  opendv check-mapping schemas/roads_chi25_mapping.yaml
  opendv check-data data/processed/catalog_meta_analysis
  opendv review queue --batch-dir data/processed/catalog_meta_analysis
  opendv suggest answers.csv
  opendv reference plan mental_demand --difference 2
"""


#: Commands whose module has a ``main(argv) -> exit code``: name -> (module, help, extra that it needs).
_MODULE_COMMANDS = {
    "check-data": ("opendv.data_checks", "Check a standardized batch for rows, scales and values that look wrong", ""),
    "suggest": ("opendv.decision_mapping", "Suggest a mapping for one file with a local decision model", "llm"),
    "reference": ("opendv.human_reference", "Human reference values: describe, plan, compare", ""),
    "mcp": ("opendv.mcp_server", "Serve the schema, the checks and the reference to LLM agents (MCP)", "mcp"),
}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="opendv",
        description=(
            "OpenDV-HCI: schema-driven standardization and meta-analysis "
            "of dependent variables in HCI research."
        ),
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-V", "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", title="commands")

    # Delegating commands have no options of their own (add_help=False), so
    # -h/--help reaches the delegate's parser along with the other arguments.
    subparsers.add_parser(
        "standardize",
        help="Run single-study DV standardization",
        add_help=False,
    )
    subparsers.add_parser(
        "batch",
        help="Run batch standardization across multiple studies",
        add_help=False,
    )
    subparsers.add_parser(
        "analyze",
        help="Run multi-study meta-analysis",
        add_help=False,
    )
    subparsers.add_parser(
        "validate",
        help="Validate a DV standardization schema",
        usage="opendv validate [-h] path/to/schema.yaml",
    )
    subparsers.add_parser(
        "ui",
        help="Start the Streamlit interface",
        description="Start the Streamlit app; further arguments go to `streamlit run`.",
    )
    subparsers.add_parser(
        "check-mapping",
        help="Check a study mapping file against the schema before running the batch",
        add_help=False,
    )
    for name, text in _MODULE_COMMANDS.items():
        subparsers.add_parser(name, help=text[1], add_help=False)
    subparsers.add_parser("plugins", help="List installed OpenDV plugins")
    subparsers.add_parser(
        "review",
        help="Review LLM and unmapped column mappings (queue / apply / summary)",
        add_help=False,
    )

    return parser


def _run_standardize(argv: list[str]) -> None:
    try:
        from opendv.convert_dv import main
    except ImportError as exc:
        print(
            f"Error: could not import opendv.convert_dv ({exc}).\n"
            "Make sure the package is installed: pip install -e .",
            file=sys.stderr,
        )
        sys.exit(1)
    sys.argv = ["opendv-standardize", *argv]
    main()


def _run_batch(argv: list[str]) -> None:
    try:
        from opendv.run_batch_standardization import main
    except ImportError as exc:
        print(
            f"Error: could not import opendv.run_batch_standardization ({exc}).\n"
            "Make sure the package is installed: pip install -e .",
            file=sys.stderr,
        )
        sys.exit(1)
    sys.argv = ["opendv-batch", *argv]
    sys.exit(main())


def _run_analyze(argv: list[str]) -> None:
    try:
        from opendv.analysis.multi_study_analysis import main
    except ImportError as exc:
        print(
            f"Error: could not import opendv.analysis.multi_study_analysis ({exc}).\n"
            "Make sure the package is installed: pip install -e .",
            file=sys.stderr,
        )
        sys.exit(1)
    sys.argv = ["opendv-analyze", *argv]
    main()


def _run_validate(argv: list[str]) -> None:
    try:
        from opendv.validate_schema import load_schema, validate
    except ImportError as exc:
        print(
            f"Error: could not import opendv.validate_schema ({exc}).\n"
            "Make sure the package is installed: pip install -e .",
            file=sys.stderr,
        )
        sys.exit(1)

    if not argv:
        print("Usage: opendv validate <path/to/schema.yaml>", file=sys.stderr)
        sys.exit(1)

    schema_path = argv[0]
    print("=" * 60)
    print("OpenDV-HCI Schema Validator")
    print("=" * 60)
    print(f"Validating: {schema_path}\n")

    try:
        schema = load_schema(schema_path)
    except FileNotFoundError:
        print(f"[ERROR] File not found: {schema_path}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"[ERROR] Could not load schema: {exc}", file=sys.stderr)
        sys.exit(1)

    issues = validate(schema, schema_path)
    if issues:
        print(f"[ERROR] Schema validation FAILED with {len(issues)} issue(s):\n")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
        print()
        sys.exit(1)

    print("[OK] Schema is valid!\n")


def _run_check_mapping(argv: list[str]) -> None:
    from opendv.mapping_check import main

    sys.exit(main(argv))


def _run_review(argv: list[str]) -> None:
    from opendv.mapping_review import main

    sys.argv = ["opendv-review", *argv]
    main(argv)


def _run_ui(argv: list[str]) -> None:
    import subprocess
    from importlib.util import find_spec
    from pathlib import Path

    if find_spec("streamlit") is None:
        sys.exit(f"opendv ui: {install_hint('streamlit', 'ui')}")
    app = Path(__file__).resolve().parent / "ui" / "app.py"
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app), *argv]))


def _run_plugins(argv: list[str]) -> None:
    import json

    from opendv.plugins import load_plugins

    print(json.dumps(load_plugins(), indent=2))


def _run_module(name: str, argv: list[str]) -> None:
    import importlib

    module, _, extra = _MODULE_COMMANDS[name]
    try:
        run = importlib.import_module(module).main
    except ImportError as exc:
        if not extra:
            raise
        package = (exc.name or extra).partition(".")[0]
        sys.exit(f"opendv {name}: {exc}. {install_hint(package, extra)}")
    sys.exit(run(argv))


_DISPATCH = {
    **{name: functools.partial(_run_module, name) for name in _MODULE_COMMANDS},
    "standardize": _run_standardize,
    "batch": _run_batch,
    "analyze": _run_analyze,
    "validate": _run_validate,
    "check-mapping": _run_check_mapping,
    "review": _run_review,
    "ui": _run_ui,
    "plugins": _run_plugins,
}


def main() -> None:
    parser = _build_parser()

    # Parse only the first argument to identify the subcommand;
    # remaining argv is forwarded to the delegate so each module
    # can use its own argparse independently.
    args, remaining = parser.parse_known_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    _DISPATCH[args.command](remaining)


if __name__ == "__main__":
    main()
