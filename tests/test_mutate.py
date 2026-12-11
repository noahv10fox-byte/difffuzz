"""Unit tests for difffuzz.mutate module.

Tests the mutation engine functions without needing a real target.
"""
import random
import pytest

from difffuzz.mutate import mutate, havoc, load_tokens, INTERESTING, OPS


def test_mutate_returns_bytes():
    """mutate returns bytes."""
    seed = b"AAAABBBB"
    rng = random.Random(42)
    result = mutate(seed, rng=rng)
    assert isinstance(result, bytes)
    assert len(result) >= 1  # mutate never returns empty


def test_havoc_returns_bytes():
    """havoc returns bytes."""
    seed = b"AAAABBBB"
    rng = random.Random(42)
    result = havoc(seed, rng=rng)
    assert isinstance(result, bytes)
    assert len(result) >= 1


def test_load_tokens_returns_tuple():
    """load_tokens returns a tuple of token bytes."""
    # Create a temp dictionary file
    import tempfile
    import os
    with tempfile.NamedTemporaryFile(mode='w', suffix='.dict', delete=False) as f:
        f.write("GET\nPOST\nPUT\n")
        dict_path = f.name
    try:
        tokens = load_tokens(dict_path)
        assert isinstance(tokens, tuple)
        assert len(tokens) > 0
    finally:
        os.unlink(dict_path)


def test_interesting_is_tuple():
    """INTERESTING is a tuple."""
    assert isinstance(INTERESTING, tuple)


def test_ops_is_tuple():
    """OPS is a tuple."""
    assert isinstance(OPS, tuple)


def test_mutate_with_tokens():
    """mutate works with tokens argument."""
    seed = b"AAAABBBB"
    rng = random.Random(42)
    tokens = (b"\x00", b"\x01")
    result = mutate(seed, rng=rng, tokens=tokens)
    assert isinstance(result, bytes)


def test_mutate_with_rounds():
    """mutate works with rounds argument."""
    seed = b"AAAABBBB"
    rng = random.Random(42)
    result = mutate(seed, rng=rng, rounds=3)
    assert isinstance(result, bytes)