"""A test target that disagrees with target_a in two ways."""

import sys

data = sys.stdin.buffer.read()
if b"FZdiff" in data:
    sys.exit(2)
if b"FZcrash" in data:
    raise ValueError("the input asked for a crash")
sys.stdout.write("ok\n")
sys.exit(0)
