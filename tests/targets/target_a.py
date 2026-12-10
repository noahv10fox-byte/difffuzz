"""A test target. Reads stdin and always exits 0."""

import sys

data = sys.stdin.buffer.read()
if b"FZleft" in data:
    sys.exit(3)
sys.stdout.write("ok\n")
sys.exit(0)
