"""Real-Time WebSocket Broadcast Channels (telemetry, incidents, agent, optimization)."""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Set
from fastapi import WebSocket


class WebSocketHub:
    """Manages channel-scoped WebSocket subscribers with thread-safe async broadcast."""

    def __init__(self):
        self.channels: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.channels[channel].add(websocket)

    async def disconnect(self, channel: str, websocket: WebSocket) -> None:
        async with self._lock:
            self.channels[channel].discard(websocket)

    async def broadcast(self, channel: str, event_type: str, payload: Dict[str, Any]) -> int:
        message = {
            "channel": channel,
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        async with self._lock:
            sockets = list(self.channels.get(channel, ()))
        delivered = 0
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(message)
                delivered += 1
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self.channels[channel].discard(ws)
        return delivered

    def channel_counts(self) -> Dict[str, int]:
        return {ch: len(conns) for ch, conns in self.channels.items()}


ws_hub = WebSocketHub()
