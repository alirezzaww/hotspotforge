import argparse
import re
from pathlib import Path

EXPECTED = {
    "column_name": '", Class"',
    "packet_xlat": '", \'%{Class}\'"',
    "reply_xlat": '", \'%{reply:Class}\'"'
}


def enable_class(content):
    pattern = re.compile(
        r"(?ms)^([ \t]*class[ \t]*\{[ \t]*\n)"
        r"(.*?)"
        r"(^[ \t]*\})"
    )

    matches = list(pattern.finditer(content))

    if len(matches) != 1:
        raise ValueError("Expected exactly one Class section")

    match = matches[0]
    section = match.group(2)

    for key, expected in EXPECTED.items():
        field = re.compile(
            r"(?m)^([ \t]*"
            + re.escape(key)
            + r"[ \t]*=[ \t]*)"
            + r"(?:#[ \t]*)?"
            + re.escape(expected)
            + r"[ \t]*$"
        )

        section, count = field.subn(
            lambda m: m.group(1) + expected,
            section
        )

        if count != 1:
            raise ValueError(
                "Unexpected Class parameter: " + key
            )

    return (
        content[:match.start(2)]
        + section
        + content[match.end(2):]
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    source = Path(args.input)
    output = Path(args.output)

    if source.resolve() == output.resolve():
        raise ValueError("In-place modification forbidden")

    result = enable_class(source.read_text())

    with output.open("x") as handle:
        handle.write(result)

    print("PASS: Accounting Class enabled")
    print("PASS: Original SQL queries preserved")


if __name__ == "__main__":
    main()
