"""Lightweight Pure-Python Asyncio MQTT 3.1.1 Local Broker Fallback.

Used automatically on Windows when external Mosquitto daemon is not running,
enabling genuine TCP MQTT 3.1.1 pub/sub via paho-mqtt over 127.0.0.1:1883.
"""

import asyncio
import logging
import struct
from typing import Dict, List, Set, Tuple

logger = logging.getLogger("campus_nexus.mqtt_broker")


def _encode_remaining_length(length: int) -> bytes:
    out = bytearray()
    while True:
        byte = length % 128
        length //= 128
        if length > 0:
            byte |= 0x80
        out.append(byte)
        if length == 0:
            break
    return bytes(out)


def _topic_matches(sub_filter: str, topic: str) -> bool:
    if sub_filter == "#" or sub_filter == topic:
        return True
    f_parts = sub_filter.split("/")
    t_parts = topic.split("/")
    for i, fp in enumerate(f_parts):
        if fp == "#":
            return True
        if i >= len(t_parts):
            return False
        if fp != "+" and fp != t_parts[i]:
            return False
    return len(f_parts) == len(t_parts)


class EmbeddedMQTTBroker:
    """Minimal compliant MQTT 3.1.1 broker supporting CONNECT, SUBSCRIBE, PUBLISH (QoS 0/1), PINGREQ, DISCONNECT."""

    def __init__(self, host: str = "127.0.0.1", port: int = 1883):
        self.host = host
        self.port = port
        self._server: asyncio.AbstractServer | None = None
        self._clients: Dict[asyncio.StreamWriter, Set[str]] = {}

    async def start(self) -> bool:
        try:
            self._server = await asyncio.start_server(self._handle_client, self.host, self.port)
            sock = self._server.sockets[0].getsockname()
            self.port = int(sock[1])
            logger.info("Embedded local MQTT 3.1.1 broker listening on %s:%s", self.host, self.port)
            return True
        except OSError as exc:
            logger.info("MQTT port %s:%s already occupied (external Mosquitto likely active): %s", self.host, self.port, exc)
            return False

    async def stop(self) -> None:
        for writer in list(self._clients.keys()):
            try:
                writer.close()
            except Exception:
                pass
        self._clients.clear()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _read_remaining_length(self, reader: asyncio.StreamReader) -> int:
        multiplier = 1
        value = 0
        while True:
            b = await reader.readexactly(1)
            encoded = b[0]
            value += (encoded & 127) * multiplier
            if (encoded & 128) == 0:
                return value
            multiplier *= 128

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._clients[writer] = set()
        try:
            while True:
                header = await reader.readexactly(1)
                packet_type = header[0] >> 4
                flags = header[0] & 0x0F
                rem_len = await self._read_remaining_length(reader)
                payload = await reader.readexactly(rem_len) if rem_len > 0 else b""

                if packet_type == 1:  # CONNECT -> CONNACK
                    writer.write(b"\x20\x02\x00\x00")
                    await writer.drain()
                elif packet_type == 3:  # PUBLISH
                    topic_len = struct.unpack("!H", payload[:2])[0]
                    topic = payload[2:2 + topic_len].decode("utf-8", errors="ignore")
                    idx = 2 + topic_len
                    qos = (flags >> 1) & 0x03
                    pkt_id = None
                    if qos > 0:
                        pkt_id = struct.unpack("!H", payload[idx:idx + 2])[0]
                        idx += 2
                    msg_body = payload[idx:]
                    if qos == 1 and pkt_id is not None:
                        writer.write(b"\x40\x02" + struct.pack("!H", pkt_id))
                        await writer.drain()
                    await self._fan_out(topic, msg_body)
                elif packet_type == 8:  # SUBSCRIBE -> SUBACK
                    pkt_id = struct.unpack("!H", payload[:2])[0]
                    idx = 2
                    granted: List[int] = []
                    while idx < len(payload):
                        tlen = struct.unpack("!H", payload[idx:idx + 2])[0]
                        idx += 2
                        filt = payload[idx:idx + tlen].decode("utf-8", errors="ignore")
                        idx += tlen
                        qos_req = payload[idx]
                        idx += 1
                        self._clients[writer].add(filt)
                        granted.append(min(qos_req, 1))
                    ack = struct.pack("!H", pkt_id) + bytes(granted)
                    writer.write(b"\x90" + _encode_remaining_length(len(ack)) + ack)
                    await writer.drain()
                elif packet_type == 12:  # PINGREQ -> PINGRESP
                    writer.write(b"\xd0\x00")
                    await writer.drain()
                elif packet_type == 14:  # DISCONNECT
                    break
        except (asyncio.IncompleteReadError, ConnectionResetError, OSError):
            pass
        finally:
            self._clients.pop(writer, None)
            try:
                writer.close()
            except Exception:
                pass

    async def _fan_out(self, topic: str, body: bytes) -> None:
        topic_bytes = topic.encode("utf-8")
        frame_body = struct.pack("!H", len(topic_bytes)) + topic_bytes + body
        packet = b"\x30" + _encode_remaining_length(len(frame_body)) + frame_body
        dead: List[asyncio.StreamWriter] = []
        for client_writer, subs in list(self._clients.items()):
            if any(_topic_matches(s, topic) for s in subs):
                try:
                    client_writer.write(packet)
                    await client_writer.drain()
                except Exception:
                    dead.append(client_writer)
        for d in dead:
            self._clients.pop(d, None)
