# Maelstrom Plugin - Project Maelstrom Integration
# Manages the C# game client bridge for Wizard101 automation


def __getattr__(name: str):
    if name in {"MaelstromPlugin", "register"}:
        from .plugin import MaelstromPlugin, register

        return {"MaelstromPlugin": MaelstromPlugin, "register": register}[name]
    raise AttributeError(name)


__all__ = ["MaelstromPlugin", "register"]
