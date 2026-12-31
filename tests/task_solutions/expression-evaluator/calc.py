"""Reference solution for expression-evaluator."""

_DIGITS = "0123456789"


class _Parser:
    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._pos = 0

    def _peek(self) -> str | None:
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return None

    def _consume(self) -> str:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def parse(self) -> float:
        if not self._tokens:
            raise ValueError("Empty expression")
        value = self._expr()
        if self._pos != len(self._tokens):
            raise ValueError(f"Unexpected token: {self._tokens[self._pos]!r}")
        return value

    def _expr(self) -> float:
        value = self._term()
        while (tok := self._peek()) in {"+", "-"}:
            self._consume()
            right = self._term()
            value = value + right if tok == "+" else value - right
        return value

    def _term(self) -> float:
        value = self._unary()
        while (tok := self._peek()) in {"*", "/"}:
            self._consume()
            right = self._unary()
            value = value * right if tok == "*" else value / right
        return value

    def _unary(self) -> float:
        # A loop, not recursion: task.md puts no limit on chained signs.
        sign = 1
        while self._peek() in {"+", "-"}:
            if self._consume() == "-":
                sign = -sign
        return sign * self._primary()

    def _primary(self) -> float:
        tok = self._peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            self._consume()
            value = self._expr()
            if self._peek() != ")":
                raise ValueError("Missing closing parenthesis")
            self._consume()
            return value
        self._consume()
        try:
            return float(tok)
        except ValueError as exc:
            raise ValueError(f"Invalid token: {tok!r}") from exc


def _tokenize(expr: str) -> list[str]:
    tokens: list[str] = []
    idx = 0
    n = len(expr)
    while idx < n:
        ch = expr[idx]
        if ch.isspace():
            idx += 1
        elif ch in "+-*/()":
            tokens.append(ch)
            idx += 1
        elif ch in _DIGITS or ch == ".":
            start = idx
            dots = 0
            while idx < n and (expr[idx] in _DIGITS or expr[idx] == "."):
                if expr[idx] == ".":
                    dots += 1
                    if dots > 1:
                        raise ValueError("Invalid number literal")
                idx += 1
            num = expr[start:idx]
            if num == ".":
                raise ValueError("Invalid number literal")
            tokens.append(num)
        else:
            raise ValueError(f"Unexpected character: {ch!r}")
    return tokens


def evaluate(expr: str) -> float:
    """Evaluate an arithmetic expression without using eval."""
    return _Parser(_tokenize(expr)).parse()
