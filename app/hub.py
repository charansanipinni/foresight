"""Live connections. engine.py decides what each screen may see."""

from fastapi import WebSocket


class Hub:
    def __init__(self):
        self.open: dict[str, set[WebSocket]] = {}
        self.shown: dict[str, dict] = {}

    def add(self, key: str, socket: WebSocket) -> None:
        self.open.setdefault(key, set()).add(socket)

    def remove(self, key: str, socket: WebSocket) -> bool:
        """True when that was the last screen of this person."""
        sockets = self.open.get(key, set())
        sockets.discard(socket)
        if not sockets:
            self.open.pop(key, None)
            self.shown.pop(key, None)
        return not sockets

    async def send(self, key: str, message: dict) -> None:
        for socket in list(self.open.get(key, ())):
            try:
                await socket.send_json(message)
            except Exception:  # it closed at this very moment
                pass

    async def state(self, key: str, view: dict) -> None:
        if key in self.open and self.shown.get(key) != view:
            self.shown[key] = view
            await self.send(key, {"type": "state", **view})

    async def close(self, keys: list[str]) -> None:
        for key in keys:
            for socket in list(self.open.pop(key, ())):
                try:
                    await socket.close(4404)
                except Exception:
                    pass
