"""Command-line interface for the PDF resume parser."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import ResumeParseError, parse_resume


def main() -> None:
    cli = argparse.ArgumentParser(description="Parse a PDF resume and write data/resume.json.")
    cli.add_argument("pdf", help="Path to a text-based resume PDF")
    args = cli.parse_args()

    try:
        result = parse_resume(args.pdf)
    except ResumeParseError as exc:
        cli.error(str(exc))

    output = Path(__file__).resolve().parents[1] / "data" / "resume.json"
    payload = json.dumps(result, indent=2)
    temporary_path = None
    try:
        output.parent.mkdir(exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=output.parent, delete=False
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(payload + "\n")
        temporary_path.replace(output)
    except OSError as exc:
        cli.error(f"Could not write {output}: {exc}")
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    print(payload)


if __name__ == "__main__":
    main()
