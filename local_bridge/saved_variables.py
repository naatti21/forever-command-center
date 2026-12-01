"""Parse the literal FCCDB assignment written by the WoW client."""

from __future__ import annotations

import math
import re
from typing import cast


MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TABLE_DEPTH = 64
MAX_TABLE_FIELDS = 100_000
_MAX_NUMBER_LENGTH = 128

_WHITESPACE = re.compile(r"[ \t\r\n\f\v]+")
_NEWLINE = re.compile(r"\r\n|\n\r|\r|\n")
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
_LONG_BRACKET = re.compile(r"\[(=*)\[")
_NUMBER = re.compile(
    r"-?(?:0[xX][0-9A-Fa-f]+|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)"
)
_DECIMAL_ESCAPE = re.compile(r"[0-9]{1,3}")
_STRING_RUN = {'"': re.compile(r'[^"\\\r\n]+'), "'": re.compile(r"[^'\\\r\n]+")}
_ESCAPED_BYTES = {
    "a": b"\a", "b": b"\b", "f": b"\f", "n": b"\n", "r": b"\r",
    "t": b"\t", "v": b"\v", "\\": b"\\", '"': b'"', "'": b"'",
}
_SCALARS = {"true": True, "false": False, "nil": None}
_LUA_KEYWORDS = frozenset((
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function",
    "if", "in", "local", "nil", "not", "or", "repeat", "return", "then", "true",
    "until", "while",
))


class SavedVariablesError(ValueError):
    """The input is malformed, unsupported, or exceeds a documented limit."""


def parse_saved_variables(text: str) -> dict[str, object]:
    """Return the FCCDB table as JSON-compatible data without evaluating Lua.

    String-key tables and empty tables become dictionaries. Tables with keys
    1 through n become lists. Mixed, sparse, and duplicate keys are rejected.
    """
    if len(text) > MAX_FILE_BYTES:
        raise SavedVariablesError("SavedVariables exceed the file size limit")
    try:
        byte_count = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        raise SavedVariablesError("SavedVariables contain invalid UTF-8 text") from None
    if byte_count > MAX_FILE_BYTES:
        raise SavedVariablesError("SavedVariables exceed the file size limit")
    return _Parser(text.removeprefix("\ufeff")).parse()


class _Parser:
    def __init__(self, text: str) -> None:
        self.text = text
        self.position = 0
        self.field_count = 0

    def parse(self) -> dict[str, object]:
        self._skip_trivia()
        assignment = _IDENTIFIER.match(self.text, self.position)
        if not assignment or assignment[0] != "FCCDB":
            raise self._error("Expected the FCCDB assignment")
        self.position = assignment.end()
        self._expect("=", "Expected '=' after FCCDB")
        self._expect("{", "Expected the FCCDB table")
        table = self._table(1)
        if not isinstance(table, dict):
            raise self._error("Expected string keys in the FCCDB table")
        self._consume(";")
        self._skip_trivia()
        if self.position != len(self.text):
            raise self._error("Unexpected content after the FCCDB assignment")
        return table

    def _error(self, reason: str) -> SavedVariablesError:
        line = 1
        line_start = 0
        for newline in _NEWLINE.finditer(self.text, 0, self.position):
            line += 1
            line_start = newline.end()
        return SavedVariablesError(f"{reason} at line {line}, column {self.position - line_start + 1}")

    def _skip_trivia(self) -> None:
        while True:
            whitespace = _WHITESPACE.match(self.text, self.position)
            if whitespace:
                self.position = whitespace.end()
            if not self.text.startswith("--", self.position):
                return
            self.position += 2
            bracket = _LONG_BRACKET.match(self.text, self.position)
            if bracket:
                self._long_bracket_end(bracket, "Unterminated long comment")
            else:
                newline = _NEWLINE.search(self.text, self.position)
                self.position = newline.end() if newline else len(self.text)

    def _consume(self, token: str) -> bool:
        self._skip_trivia()
        if not self.text.startswith(token, self.position):
            return False
        self.position += len(token)
        return True

    def _expect(self, token: str, reason: str) -> None:
        if not self._consume(token):
            raise self._error(reason)

    def _long_bracket_end(self, opening: re.Match[str], reason: str) -> int:
        closing = f"]{opening[1]}]"
        end = self.text.find(closing, opening.end())
        if end == -1:
            raise self._error(reason)
        self.position = end + len(closing)
        return end

    def _quoted_string(self, quote: str) -> str:
        result = bytearray()
        self.position += 1
        while self.position < len(self.text):
            run = _STRING_RUN[quote].match(self.text, self.position)
            if run:
                result.extend(run[0].encode("utf-8"))
                self.position = run.end()
                continue
            marker = self.text[self.position]
            if marker == quote:
                self.position += 1
                try:
                    return result.decode("utf-8")
                except UnicodeDecodeError:
                    raise self._error("String contains invalid UTF-8 bytes") from None
            if marker != "\\":
                break
            self.position += 1
            escape = self.text[self.position:self.position + 1]
            if escape in _ESCAPED_BYTES:
                result.extend(_ESCAPED_BYTES[escape])
                self.position += 1
                continue
            newline = _NEWLINE.match(self.text, self.position)
            if newline:
                result.extend(b"\n")
                self.position = newline.end()
                continue
            decimal = _DECIMAL_ESCAPE.match(self.text, self.position)
            if decimal and int(decimal[0]) <= 255:
                result.append(int(decimal[0]))
                self.position = decimal.end()
                continue
            raise self._error("Invalid string escape")
        raise self._error("Unterminated quoted string")

    def _scalar(self) -> object:
        self._skip_trivia()
        marker = self.text[self.position:self.position + 1]
        if marker in _STRING_RUN:
            return self._quoted_string(marker)
        bracket = _LONG_BRACKET.match(self.text, self.position)
        if bracket:
            end = self._long_bracket_end(bracket, "Unterminated long string")
            initial_newline = _NEWLINE.match(self.text, bracket.end(), end)
            start = initial_newline.end() if initial_newline else bracket.end()
            return _NEWLINE.sub("\n", self.text[start:end])

        number = _NUMBER.match(self.text, self.position)
        if number:
            if number.end() - number.start() > _MAX_NUMBER_LENGTH:
                raise self._error("Numeric literal exceeds the length limit")
            token = number[0]
            self.position = number.end()
            if token.lstrip("-")[:2].lower() == "0x":
                return int(token, 16)
            if any(marker in token for marker in ".eE"):
                value = float(token)
                if not math.isfinite(value):
                    raise self._error("Expected a finite number")
                return value
            return int(token)

        word = _IDENTIFIER.match(self.text, self.position)
        if word and word[0] in _SCALARS:
            self.position = word.end()
            return _SCALARS[word[0]]
        raise self._error("Expected a literal value")

    def _table_key(self, next_index: int) -> tuple[str | int, bool]:
        if self.text.startswith("[", self.position) and not _LONG_BRACKET.match(self.text, self.position):
            self.position += 1
            key = self._scalar()
            if type(key) is float and key.is_integer():
                key = int(key)
            if type(key) is not str and (type(key) is not int or key < 1):
                raise self._error("Expected a string or positive integer table key")
            self._expect("]", "Expected ']' after the table key")
            self._expect("=", "Expected '=' after the table key")
            return key, False

        name = _IDENTIFIER.match(self.text, self.position)
        if name and name[0] not in _LUA_KEYWORDS:
            start = self.position
            self.position = name.end()
            if self._consume("="):
                return name[0], False
            self.position = start
        return next_index, True

    def _table(self, depth: int) -> dict[str, object] | list[object]:
        if depth > MAX_TABLE_DEPTH:
            raise self._error("Table exceeds the nesting limit")
        fields: dict[str | int, object] = {}
        next_index = 1
        integer_keys = 0
        largest_index = 0
        while not self._consume("}"):
            self.field_count += 1
            if self.field_count > MAX_TABLE_FIELDS:
                raise self._error("Tables exceed the total field limit")
            key, implicit = self._table_key(next_index)
            if implicit:
                next_index += 1
            if key in fields:
                raise self._error("Duplicate table key")
            if isinstance(key, int):
                integer_keys += 1
                largest_index = max(largest_index, key)
            fields[key] = self._table(depth + 1) if self._consume("{") else self._scalar()
            self._skip_trivia()
            separator = self.text[self.position:self.position + 1]
            if separator != "}":
                if separator not in {",", ";"}:
                    raise self._error("Expected a table separator or closing brace")
                self.position += 1

        if not integer_keys:
            return cast(dict[str, object], fields)
        if integer_keys != len(fields) or largest_index != integer_keys:
            raise self._error("Expected only contiguous positive integer keys in an array table")
        return [fields[index] for index in range(1, integer_keys + 1)]
