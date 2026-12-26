#!/usr/bin/env python3
#
# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT
#
"""Offline UCUM case-sensitive expression parser and dimension algebra.

Validates a UCUM code against the pinned atom table derived from a
version-pinned ucum-essence.xml and computes its dimension vector over the
seven UCUM base units. Special (scale/function) units are admitted only alone,
although UCUM also lets a number scale them, and prefixes attach only to metric
atoms, so the checks a terminology server would perform online hold offline and
deterministically.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


class UcumError(ValueError):
    """A UCUM code that the pinned table cannot admit."""


@dataclass
class ParsedUnit:
    """The dimension-level meaning of one UCUM expression."""

    dimension: dict[str, int] = field(default_factory=dict)
    annotations: list[str] = field(default_factory=list)
    special_atom: str | None = None
    arbitrary_atoms: list[str] = field(default_factory=list)


def _merge(target: dict[str, int], source: dict[str, int], power: int) -> None:
    for base, exponent in source.items():
        merged = target.get(base, 0) + exponent * power
        if merged:
            target[base] = merged
        else:
            target.pop(base, None)


# A unit symbol with its exponent, or a number. Brackets keep operators inside a symbol, as in [m/s2/Hz^(1/2)].
_SYMBOL = re.compile(r"(?:\[[^\]]*\]|[^.()/{\[])+")
_NUMBER = re.compile(r"[0-9]+")
# Printable ASCII without braces.
_ANNOTATION = re.compile(r"\{([!-z|~]*)\}")


class UcumTable:
    """The pinned atom and prefix table plus the expression checks over it."""

    def __init__(self, pinned: dict) -> None:
        self.prefixes: dict[str, dict] = pinned["prefixes"]
        self.units: dict[str, dict] = pinned["units"]
        self._prefix_codes = sorted(self.prefixes, key=len, reverse=True)

    def _atom(self, token: str) -> tuple[str, dict, str | None]:
        unit = self.units.get(token)
        if unit is not None:
            return token, unit, None
        for prefix in self._prefix_codes:
            if token.startswith(prefix) and len(token) > len(prefix):
                candidate = self.units.get(token[len(prefix):])
                if candidate is not None:
                    if not candidate.get("isMetric"):
                        raise UcumError(
                            f"prefix {prefix!r} is not allowed on the "
                            f"non-metric atom {token[len(prefix):]!r}"
                        )
                    return token[len(prefix):], candidate, prefix
        raise UcumError(f"unknown UCUM atom {token!r}")

    def parse(self, expression: str) -> ParsedUnit:
        """Read an expression by the UCUM grammar, once from left to right.

        A solidus without a left side stands only at the start of the expression,
        and a number is positive and takes neither an exponent nor an annotation.
        """
        result = ParsedUnit()
        position = 0
        sign = 1
        powers = [1]
        combined = expression.startswith("/")
        needs_component = True
        if combined:
            position, sign = 1, -1
        while position < len(expression):
            character = expression[position]
            if needs_component:
                if character == "(":
                    powers.append(powers[-1] * sign)
                    position, sign = position + 1, 1
                    continue
                position = self._component(expression, position, powers[-1] * sign, result)
                needs_component = False
                continue
            if character in "./":
                sign = 1 if character == "." else -1
                needs_component = combined = True
            elif character == ")" and len(powers) > 1:
                powers.pop()
            else:
                raise UcumError(f"unexpected {character!r} in {expression!r}")
            position += 1
        if needs_component or len(powers) > 1:
            raise UcumError(f"incomplete UCUM code {expression!r}")
        if combined and result.special_atom is not None:
            raise UcumError(f"special unit {result.special_atom!r} cannot be combined")
        return result

    def _component(self, expression: str, position: int, power: int, result: ParsedUnit) -> int:
        """Read a number, a unit or an annotation, and return the position after it."""
        symbol = _SYMBOL.match(expression, position)
        end = symbol.end() if symbol else position
        annotation = _ANNOTATION.match(expression, end)
        if annotation:
            result.annotations.append(annotation.group(1))
        if symbol is None:
            if annotation is None:
                raise UcumError(f"expected a unit at position {position} of {expression!r}")
        elif _NUMBER.fullmatch(symbol.group()):
            if annotation or not symbol.group().strip("0"):
                raise UcumError(f"{expression!r} has a number that is zero or has an annotation")
        else:
            self._unit(symbol.group(), power, result)
        return annotation.end() if annotation else end

    def _unit(self, symbol: str, power: int, result: ParsedUnit) -> None:
        head = symbol.rstrip("0123456789")
        if head != symbol and head.endswith(("+", "-")):
            head = head[:-1]
        try:
            exponent = int(symbol[len(head):]) if head != symbol else None
        except ValueError:
            raise UcumError(f"the exponent of {head!r} has too many digits") from None
        atom_code, unit, _prefix = self._atom(head)
        if unit.get("isSpecial"):
            if exponent is not None:
                raise UcumError(f"special unit {atom_code!r} cannot be raised")
            result.special_atom = atom_code
        if unit.get("isArbitrary"):
            result.arbitrary_atoms.append(atom_code)
        _merge(result.dimension, unit.get("dimension", {}), (1 if exponent is None else exponent) * power)


def dimension_of(pinned: dict, expression: str) -> dict[str, int]:
    """The dimension vector of a UCUM code under the pinned table."""
    return UcumTable(pinned).parse(expression).dimension
