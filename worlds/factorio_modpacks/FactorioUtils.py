from typing import Any

import orjson
import pkgutil

# Factorio technologies are imported from a .json document in /data
def load_json_data(data_name: str) -> list[str] | dict[str, Any]:
    return orjson.loads(pkgutil.get_data(__name__, "data/" + data_name + ".json"))


def lua_string(value: Any) -> str:
    """Return a Lua-escaped string literal."""
    escaped: list[str] = []
    for character in str(value):
        if character == "\\":
            escaped.append("\\\\")
        elif character == '"':
            escaped.append('\\"')
        elif character == "\n":
            escaped.append("\\n")
        elif character == "\r":
            escaped.append("\\r")
        elif character == "\t":
            escaped.append("\\t")
        elif ord(character) < 32 or ord(character) == 127:
            escaped.append(f"\\{ord(character):03d}")
        else:
            escaped.append(character)
    return '"' + "".join(escaped) + '"'

class FactorioElement:
    name: str

    def __repr__(self):
        return f"{self.__class__.__name__}({self.name})"

    def __hash__(self):
        return hash(self.name)
