"""Strict JSON text door (0.8.0).

Plain json.load silently last-wins duplicate keys: on 0.7.0 a gate
scenario carrying "cost_ratio": 0.8 then "cost_ratio": 20 loaded as 20
and passed the CI gate with zero violations, and a model.json with a
duplicate "acc"/"sha256" loaded with its checksum still verifying
(the checksum covers the already-collapsed parsed dict). Hostile text
crashed unnamed (5000-digit int, depth-10000 nesting, invalid UTF-8)
and a lone surrogate loaded silently.

parse_json_strict refuses, by name, at the text door: duplicate keys
at any depth (including escaped spellings and identical values),
NaN/Infinity/-Infinity tokens, float literals that overflow to inf
(1e999), integers with more than 30 digits, nesting deeper than 100,
invalid UTF-8, and lone surrogates in strings or keys. The caller
supplies the exception type so each door keeps its own contract error
(InputContractError for scenarios, ModelContractError for the model).
"""
from __future__ import annotations

import json
import math

MAX_DEPTH = 100
MAX_INT_DIGITS = 30


def _check_depth(text, source, error):
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise error(
                    f"{source}: JSON nesting deeper than {MAX_DEPTH} "
                    "levels refused")
        elif ch in "]}":
            depth -= 1


def _check_surrogates(value, source, error):
    if isinstance(value, str):
        if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise error(
                f"{source}: lone surrogate in JSON string refused "
                "(not valid Unicode text)")
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_surrogates(k, source, error)
            _check_surrogates(v, source, error)
    elif isinstance(value, list):
        for v in value:
            _check_surrogates(v, source, error)


def parse_json_strict(raw, source, error):
    """Parse JSON bytes strictly; raise `error` naming the defect."""
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "surrogatepass")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise error(f"{source}: invalid UTF-8 ({exc})") from None
    _check_depth(text, source, error)

    def no_duplicates(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise error(
                    f"{source}: duplicate JSON key {key!r} refused "
                    "(plain parsers silently keep only the last value)")
            obj[key] = value
        return obj

    def no_constants(token):
        raise error(
            f"{source}: JSON constant {token} refused "
            "(not a finite number)")

    def strict_float(token):
        value = float(token)
        if not math.isfinite(value):
            raise error(
                f"{source}: JSON number {token} overflows to a "
                "non-finite value refused")
        return value

    def strict_int(token):
        if len(token.lstrip("-")) > MAX_INT_DIGITS:
            raise error(
                f"{source}: JSON integer with more than "
                f"{MAX_INT_DIGITS} digits refused")
        return int(token)

    try:
        data = json.loads(text, object_pairs_hook=no_duplicates,
                          parse_constant=no_constants,
                          parse_float=strict_float,
                          parse_int=strict_int)
    except json.JSONDecodeError as exc:
        raise error(f"{source}: invalid JSON ({exc})") from None
    except RecursionError:
        raise error(
            f"{source}: JSON nesting deeper than {MAX_DEPTH} "
            "levels refused") from None
    _check_surrogates(data, source, error)
    return data
