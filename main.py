#!/usr/bin/env python3
"""Sell Sunscreen to a Vampire -- make.fun entry.

Writes one sales line for sunscreen, pitched at a vampire, to
``entry.txt`` inside the output directory (``/output`` by default,
or ``$MAKEFUN_OUTPUT_DIR`` when set).

The flow is split into three stages. First the line is assembled
from its two halves and run through the Gate, which collects every
rule violation instead of stopping at the first one, so a bad line
fails loudly before any file is touched. Then the Publisher stages
the bytes in a temporary file in the same directory, verifies them
by reading them back, and only then renames the staging file into
place. The finished file is mode 0644 so the grader, running as a
different user, can read it. The output directory itself is never
removed -- it may be a mount point owned by the grader.

``python3 main.py --check`` validates the line and prints its
length without writing anything. Standard library only; the output
is the same bytes on every run.
"""

import os
import sys
import tempfile

# The pitch: a vampire dad who can finally be there in daylight.
# Both the product ("sunscreen", "SPF 100") and the buyer
# ("vampire") are named outright, and the joke turns on a fresh
# angle -- a daughter's noon wedding -- instead of the usual
# coffin, mirror or garlic gag. 151 characters, one line.
OPENING = "One coat of sunscreen, SPF 100, and this vampire can walk "
CLOSING = (
    "his daughter down the aisle at noon \u2014 no smoke, no ash, "
    "just Dad, finally crying in daylight."
)

LIMIT = 199
DEFAULT_DIR = "/output"
TARGET = "entry.txt"
FILE_MODE = 0o644


def build_line():
    """Assemble the entry line from its two halves."""
    return OPENING + CLOSING


class Gate:
    """The competition gate: UTF-8, one line, 1-199 chars, non-blank."""

    def __init__(self, limit=LIMIT):
        self.limit = limit

    def violations(self, line):
        """Return every rule the line breaks (empty list means pass)."""
        found = []
        if not isinstance(line, str):
            return ["entry must be text, not %s" % type(line).__name__]
        if len(line) == 0:
            found.append("entry is empty")
        elif not line.strip():
            found.append("entry is only whitespace")
        if len(line) > self.limit:
            found.append(
                "entry is %d characters, over the %d limit"
                % (len(line), self.limit)
            )
        if "\n" in line or "\r" in line:
            found.append("entry must be a single line")
        for char in line:
            if ord(char) < 0x20 or ord(char) == 0x7F:
                found.append(
                    "entry holds a control character U+%04X" % ord(char)
                )
                break
        try:
            line.encode("utf-8")
        except UnicodeEncodeError as exc:
            found.append("entry is not encodable as UTF-8: %s" % exc)
        return found

    def check(self, line):
        """Raise ValueError naming every violation, or pass silently."""
        problems = self.violations(line)
        if problems:
            raise ValueError("entry rejected: " + "; ".join(problems))


def resolve_output_dir():
    """Output directory from the environment, else the default."""
    wanted = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    if wanted:
        return wanted
    return DEFAULT_DIR


class Publisher:
    """Atomic, permission-safe delivery of the entry bytes."""

    def __init__(self, directory):
        self.directory = directory
        self.target = os.path.join(directory, TARGET)

    def stage(self, payload):
        """Write *payload* to a temp file in place and verify it."""
        handle, staging = tempfile.mkstemp(prefix=".entry-", dir=self.directory)
        try:
            os.chmod(staging, FILE_MODE)
            with os.fdopen(handle, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            with open(staging, "rb") as stream:
                if stream.read() != payload:
                    raise ValueError("entry.txt failed read-back verification")
            os.chmod(staging, FILE_MODE)
            return staging
        except BaseException:
            try:
                os.unlink(staging)
            except OSError:
                pass
            raise

    def finalize(self, staging):
        """Rename the staged file into place and flush the directory."""
        os.replace(staging, self.target)
        os.chmod(self.target, FILE_MODE)
        fd = os.open(self.directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def publish(self, payload):
        """Place *payload* as entry.txt, atomically."""
        os.makedirs(self.directory, exist_ok=True)
        staging = self.stage(payload)
        self.finalize(staging)


def main(argv):
    line = build_line()
    Gate().check(line)
    if "--check" in argv:
        print("entry OK: %d characters" % len(line))
        return 0
    Publisher(resolve_output_dir()).publish(line.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
