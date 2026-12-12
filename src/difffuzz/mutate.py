"""Input mutation.

Every function takes a `random.Random`, so a run is reproducible from its seed.
The mutations are the usual ones: bit flips, byte changes, interesting values,
block insert and delete, duplication, splicing and dictionary tokens.
"""

from __future__ import annotations

import random

INTERESTING = (
    0x00,
    0x01,
    0x7F,
    0x80,
    0xFF,
    0x7FFF,
    0x8000,
    0xFFFF,
    0x7FFFFFFF,
    0x80000000,
    0xFFFFFFFF,
)

OPS = ("bit", "byte", "interesting", "insert", "delete", "duplicate", "splice", "token")


def _at(data: bytearray, rng: random.Random) -> int:
    return rng.randrange(len(data)) if data else 0


def mutate(
    data: bytes,
    rng: random.Random,
    other: bytes = b"",
    tokens: tuple[bytes, ...] = (),
    rounds: int | None = None,
) -> bytes:
    """Return a mutated copy of `data`. Never returns less than one byte."""
    out = bytearray(data)
    for _ in range(rounds if rounds is not None else rng.randint(1, 6)):
        op = rng.choice(OPS)
        if op == "bit" and out:
            index = _at(out, rng)
            out[index] ^= 1 << rng.randrange(8)
        elif op == "byte" and out:
            out[_at(out, rng)] = rng.randrange(256)
        elif op == "interesting" and out:
            index = _at(out, rng)
            width = rng.choice((1, 2, 4))
            value = rng.choice(INTERESTING) & ((1 << (8 * width)) - 1)
            out[index : index + width] = value.to_bytes(width, "little")
        elif op == "insert":
            index = rng.randrange(len(out) + 1)
            width = rng.randint(1, 8)
            out[index:index] = bytes(rng.randrange(256) for _ in range(width))
        elif op == "delete" and out:
            index = _at(out, rng)
            width = rng.randint(1, min(8, len(out) - index))
            del out[index : index + width]
        elif op == "duplicate" and out:
            index = _at(out, rng)
            width = rng.randint(1, min(16, len(out) - index))
            out[index:index] = out[index : index + width]
        elif op == "splice" and other:
            cut_self = rng.randrange(len(out) + 1)
            cut_other = rng.randrange(len(other) + 1)
            out = bytearray(out[:cut_self] + other[cut_other:])
        elif op == "token" and tokens:
            token = rng.choice(tokens)
            index = rng.randrange(len(out) + 1)
            out[index:index] = token
    return bytes(out) or b"\x00"


def havoc(
    data: bytes, rng: random.Random, other: bytes = b"", tokens: tuple[bytes, ...] = ()
) -> bytes:
    """Apply many mutations at once, to leave the neighbourhood of the seed."""
    return mutate(data, rng, other, tokens, rounds=rng.randint(4, 16))


def load_tokens(path: str) -> tuple[bytes, ...]:
    """Read a dictionary file: one token per line, `\\n` escapes allowed."""
    tokens = []
    with open(path, "rb") as handle:
        for line in handle.read().splitlines():
            if not line or line.startswith(b"#"):
                continue
            tokens.append(line.replace(b"\\n", b"\n").replace(b"\\x00", b"\x00"))
    return tuple(tokens)
