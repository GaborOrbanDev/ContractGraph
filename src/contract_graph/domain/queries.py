import re
from functools import lru_cache
from pathlib import Path

import yaml

PARAMETER = re.compile(r"\$\{(\w+)\}")

# What the application reads back. A schema may define more, but not fewer.
REQUIRED = ("documents", "entities", "entity_documents", "document_graph")

# A parameter is interpolated into the query text, so it must not be able to end
# the construct it sits in.
FORBIDDEN = set('<>"\\{}') | set(" \t\r\n")


class UnknownQuery(KeyError):
    pass


class QueryCatalogue:
    """The named queries from schema/queries.yml."""

    def __init__(self, config: dict):
        self._prefixes = config.get("prefixes", {})
        self._queries: dict[str, str] = config.get("queries", {})

        missing = [name for name in REQUIRED if name not in self._queries]
        if missing:
            raise ValueError(f"queries file is missing: {', '.join(missing)}")

        self._header = "\n".join(f"PREFIX {p}: <{u}>" for p, u in self._prefixes.items())

    @classmethod
    def from_file(cls, path: str | Path) -> "QueryCatalogue":
        return cls(yaml.safe_load(Path(path).read_text()))

    def names(self) -> list[str]:
        return sorted(self._queries)

    def render(self, name: str, **params: str) -> str:
        try:
            body = self._queries[name]
        except KeyError:
            raise UnknownQuery(
                f"{name!r} is not in the queries file; it has {', '.join(self.names())}"
            ) from None

        def substitute(match: re.Match) -> str:
            key = match.group(1)
            if key not in params:
                raise UnknownQuery(f"query {name!r} needs a {key!r} parameter")
            value = str(params[key])
            if FORBIDDEN & set(value):
                raise ValueError(f"{key!r} contains a character that cannot be "
                                 f"interpolated into a query: {value!r}")
            return value

        return f"{self._header}\n\n{PARAMETER.sub(substitute, body)}"


@lru_cache(maxsize=4)
def load_queries(path: str) -> QueryCatalogue:
    return QueryCatalogue.from_file(path)
