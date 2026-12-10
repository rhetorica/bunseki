"""LSL values as the test scripts report them (lsl/lsltest_header.lsl), as case files expect them, and compared.

A value is a `(type, value)` pair: ("integer", 3), ("float", 1.5), ("string", "a"), ("key", "..."),
("vector", (x, y, z)), ("rotation", (x, y, z, s)), ("list", [(type, value), ...]). Floats are Python floats holding a
32-bit value exactly (nan and the infinities included); one reported with more precision is marked inexact.
"""

from __future__ import annotations

import base64
import math
import re
import struct
from dataclasses import dataclass

TYPES = ("integer", "float", "string", "key", "vector", "rotation", "list")
TAGS = {"i": "integer", "f": "float", "s": "string", "k": "key", "v": "vector", "r": "rotation", "l": "list"}
ENCODER = {t: f"t_{tag}" for tag, t in TAGS.items()}   # the header's function for each type


class BadValue(ValueError):
    pass


@dataclass(frozen=True)
class Value:
    type: str
    value: object
    inexact: bool = False   # a float with more than 32 bits of precision (a VM that keeps doubles?)

    def to_json(self):
        """For results files: {"integer": 3}, {"float": "0x3p-1"} (floats exact, as hex), lists of those."""
        if self.type == "float":
            return {"float": f_hex(self.value) + ("~" if self.inexact else "")}
        if self.type in ("vector", "rotation"):
            return {self.type: [f_hex(c) for c in self.value]}
        if self.type == "list":
            return {"list": [v.to_json() for v in self.value]}
        return {self.type: self.value}

    def show(self) -> str:
        """As a scripter would write it."""
        if self.type == "float":
            return f_show(self.value)
        if self.type in ("vector", "rotation"):
            return "<" + ", ".join(f_show(c) for c in self.value) + ">"
        if self.type == "list":
            return "[" + ", ".join(v.show() for v in self.value) + "]"
        if self.type in ("string", "key"):
            return '"' + str(self.value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
        return str(self.value)


def f32(x: float) -> float:
    """x rounded to a 32-bit float, as LSL holds it."""
    if math.isnan(x) or math.isinf(x):
        return x
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def f_hex(x: float) -> str:
    if math.isnan(x):
        return "nan"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return x.hex()


def f_show(x: float) -> str:
    if math.isnan(x) or math.isinf(x):
        return f_hex(x)
    return repr(x) if x != int(x) or abs(x) >= 1e16 else f"{x:.1f}"


# ---------- reported by a script ----------

def decode(enc: str) -> Value:
    """One encoded value from a script's line."""
    tag, sep, body = enc.partition(":")
    if not sep or tag not in TAGS:
        raise BadValue(f"not an encoded value: {enc[:60]!r}")
    t = TAGS[tag]
    if t == "integer":
        try:
            return Value(t, int(body))
        except ValueError:
            raise BadValue(f"not an integer: {body[:60]!r}") from None
    if t == "float":
        x, inexact = _float(body)
        return Value(t, x, inexact)
    if t in ("string", "key"):
        try:
            return Value(t, base64.b64decode(body, validate=True).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise BadValue(f"not base64 text: {body[:60]!r}") from None
    if t in ("vector", "rotation"):
        parts = body.split(",")
        if len(parts) != (3 if t == "vector" else 4):
            raise BadValue(f"a {t} with {len(parts)} parts: {body[:60]!r}")
        got = [_float(p) for p in parts]
        return Value(t, tuple(x for x, _ in got), any(i for _, i in got))
    items = [decode(e) for e in body.split(";")] if body else []
    if any(v.type == "list" for v in items):
        raise BadValue("a list inside a list")
    return Value(t, items)


def _float(s: str) -> tuple[float, bool]:
    inexact = s.endswith("~")
    s = s.rstrip("~")
    if s in ("nan", "-nan"):
        return math.nan, inexact
    if s in ("inf", "-inf"):
        return float(s), inexact
    try:
        if not re.fullmatch(r"-?0x[0-9a-f]+p-?\d+", s):
            raise ValueError
        return float.fromhex(s), inexact
    except ValueError:
        raise BadValue(f"not a float: {s[:60]!r}") from None


# ---------- expected, from a case file ----------

def from_expect(spec) -> Value:
    """A case file's `expect`: a table with one key, the type: {integer = 0}, {float = 1.5}, {float = "nan"},
    {string = "a"}, {key = "..."}, {vector = [1, 2, 3]}, {rotation = [0, 0, 0, 1]},
    {list = [{integer = 1}, {string = "a"}]}. Floats are rounded to 32 bits, as LSL would hold the literal."""
    if not isinstance(spec, dict) or len(spec) != 1:
        raise BadValue(f"expect one type and its value, such as {{integer = 0}}; got {spec!r}")
    (t, v), = spec.items()
    if t not in TYPES:
        raise BadValue(f"unknown type {t!r} (one of {', '.join(TYPES)})")
    if t == "integer":
        if not isinstance(v, int) or isinstance(v, bool) or not -2 ** 31 <= v < 2 ** 31:
            raise BadValue(f"not a 32-bit integer: {v!r}")
        return Value(t, v)
    if t == "float":
        return Value(t, _expect_float(v))
    if t in ("string", "key"):
        if not isinstance(v, str):
            raise BadValue(f"a {t} is written as text: {v!r}")
        return Value(t, v)
    if t in ("vector", "rotation"):
        n = 3 if t == "vector" else 4
        if not isinstance(v, list) or len(v) != n:
            raise BadValue(f"a {t} is {n} numbers: {v!r}")
        return Value(t, tuple(_expect_float(c) for c in v))
    if not isinstance(v, list):
        raise BadValue(f"a list is an array of typed values: {v!r}")
    items = [from_expect(e) for e in v]
    if any(e.type == "list" for e in items):
        raise BadValue("a list inside a list")
    return Value(t, items)


def _expect_float(v) -> float:
    if isinstance(v, bool):
        raise BadValue(f"not a float: {v!r}")
    if isinstance(v, (int, float)):
        return f32(float(v))
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("nan", "inf", "-inf"):
            return float(s)
        try:
            return f32(float.fromhex(s) if "0x" in s else float(s))
        except ValueError:
            pass
    raise BadValue(f"not a float: {v!r}")


# ---------- compared ----------

def same(expected: Value, actual: Value, tol: float = 0.0) -> bool:
    """Same type and value. Floats exactly (as 32-bit values; nan equals nan, 0.0 and -0.0 differ) unless `tol`
    allows an absolute difference."""
    if expected.type != actual.type:
        return False
    t = expected.type
    if t == "float":
        return _same_float(expected.value, actual.value, tol)
    if t in ("vector", "rotation"):
        return all(_same_float(a, b, tol) for a, b in zip(expected.value, actual.value))
    if t == "list":
        return len(expected.value) == len(actual.value) and \
            all(same(a, b, tol) for a, b in zip(expected.value, actual.value))
    return expected.value == actual.value


def _same_float(a: float, b: float, tol: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    if tol:
        return a == b or abs(a - b) <= tol
    return a == b and math.copysign(1, a) == math.copysign(1, b)
