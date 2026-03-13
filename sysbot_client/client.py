import socket
from dataclasses import dataclass
from typing import Optional


@dataclass
class SysBotClient:
    host: str
    port: int = 6000
    timeout: float = 3.0
    _sock: Optional[socket.socket] = None

    def connect(self) -> None:
        if self._sock is not None:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect((self.host, self.port))
        self._sock = sock

    def close(self) -> None:
        if self._sock is None:
            return
        try:
            self._sock.close()
        finally:
            self._sock = None

    def _send(self, command: str) -> None:
        if self._sock is None:
            raise RuntimeError("Socket not connected")
        payload = (command + "\r\n").encode("ascii")
        self._sock.sendall(payload)

    def click(self, button: str) -> None:
        self._send(f"click {button}")

    def press(self, button: str) -> None:
        self._send(f"press {button}")

    def release(self, button: str) -> None:
        self._send(f"release {button}")

    def set_stick(self, side: str, x: int, y: int) -> None:
        self._send(f"setStick {side} {x} {y}")

    def get_title_version(self) -> int:
        self._send("getTitleVersion")
        response = self._recv_line()
        return int(response, 16)

    def get_build_id(self) -> str:
        self._send("getBuildID")
        return self._recv_line().strip()

    def get_system_language(self) -> int:
        self._send("getSystemLanguage")
        return int(self._recv_line().strip())

    def is_program_running(self, program_id: int) -> bool:
        self._send(f"isProgramRunning 0x{program_id:X}")
        return self._recv_line().strip() == "1"

    def game_info(self, field: str) -> str:
        self._send(f"game {field}")
        return self._recv_line().strip()

    def screen_off(self) -> None:
        self._send("screenOff")

    def screen_on(self) -> None:
        self._send("screenOn")

    def pixel_peek(self) -> str:
        self._send("pixelPeek")
        return self._recv_line().strip()

    def pixel_peek_bytes(self) -> bytes:
        self._send("pixelPeek")
        data = self._recv_line().strip()
        return bytes.fromhex(data)

    def charge(self) -> int:
        self._send("charge")
        return int(self._recv_line().strip())

    def touch(self, points: list[tuple[int, int]]) -> None:
        parts = ["touch"]
        for x, y in points:
            parts.append(str(x))
            parts.append(str(y))
        self._send(" ".join(parts))

    def touch_hold(self, x: int, y: int, ms: int) -> None:
        self._send(f"touchHold {x} {y} {ms}")

    def touch_draw(self, points: list[tuple[int, int]]) -> None:
        parts = ["touchDraw"]
        for x, y in points:
            parts.append(str(x))
            parts.append(str(y))
        self._send(" ".join(parts))

    def touch_cancel(self) -> None:
        self._send("touchCancel")

    def key(self, keys: list[int]) -> None:
        if not keys:
            return
        parts = ["key"] + [str(k) for k in keys]
        self._send(" ".join(parts))

    def key_mod(self, key_mod_pairs: list[tuple[int, int]]) -> None:
        if not key_mod_pairs:
            return
        parts = ["keyMod"]
        for k, m in key_mod_pairs:
            parts.append(str(k))
            parts.append(str(m))
        self._send(" ".join(parts))

    def key_multi(self, keys: list[int]) -> None:
        if not keys:
            return
        parts = ["keyMulti"] + [str(k) for k in keys]
        self._send(" ".join(parts))

    def _recv_line(self) -> str:
        if self._sock is None:
            raise RuntimeError("Socket not connected")
        data = b""
        while not data.endswith(b"\n"):
            chunk = self._sock.recv(4096)
            if not chunk:
                raise ConnectionError("Socket closed before newline was received")
            data += chunk
        raw = data[:-1]
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("shift_jis", errors="replace")

    def _read_hex(self, size: int) -> bytes:
        response = self._recv_line()
        if size > 0 and response == "":
            raise ValueError("Empty response")
        raw = bytes.fromhex(response)
        if len(raw) != size:
            raise ValueError(f"Short read: expected {size}, got {len(raw)}")
        return raw

    def peek(self, address: int, size: int) -> bytes:
        if size <= 0:
            return b""
        self._send(f"peek 0x{address:X} 0x{size:X}")
        return self._read_hex(size)

    def peek_main(self, address: int, size: int) -> bytes:
        if size <= 0:
            return b""
        self._send(f"peekMain 0x{address:X} 0x{size:X}")
        return self._read_hex(size)

    def peek_absolute(self, address: int, size: int) -> bytes:
        if size <= 0:
            return b""
        self._send(f"peekAbsolute 0x{address:X} 0x{size:X}")
        return self._read_hex(size)

    def poke(self, address: int, data: bytes) -> None:
        if not data:
            return
        hex_data = data.hex()
        self._send(f"poke 0x{address:X} 0x{hex_data}")

    def poke_main(self, address: int, data: bytes) -> None:
        if not data:
            return
        hex_data = data.hex()
        self._send(f"pokeMain 0x{address:X} 0x{hex_data}")

    def poke_absolute(self, address: int, data: bytes) -> None:
        if not data:
            return
        hex_data = data.hex()
        self._send(f"pokeAbsolute 0x{address:X} 0x{hex_data}")

    def get_main_nso_base(self) -> int:
        self._send("getMainNsoBase")
        response = self._recv_line()
        return int(response, 16)

    def get_heap_base(self) -> int:
        self._send("getHeapBase")
        response = self._recv_line()
        return int(response, 16)

    def get_title_id(self) -> int:
        self._send("getTitleID")
        response = self._recv_line()
        return int(response, 16)

    def get_version(self) -> str:
        self._send("getVersion")
        return self._recv_line().strip()

    def read_u8(self, address: int, mode: str = "heap") -> int:
        return int.from_bytes(self._peek_mode(address, 1, mode), "little", signed=False)

    def read_u16(self, address: int, mode: str = "heap") -> int:
        return int.from_bytes(self._peek_mode(address, 2, mode), "little", signed=False)

    def read_u32(self, address: int, mode: str = "heap") -> int:
        return int.from_bytes(self._peek_mode(address, 4, mode), "little", signed=False)

    def read_u64(self, address: int, mode: str = "heap") -> int:
        return int.from_bytes(self._peek_mode(address, 8, mode), "little", signed=False)

    def read_i32(self, address: int, mode: str = "heap") -> int:
        return int.from_bytes(self._peek_mode(address, 4, mode), "little", signed=True)

    def read_i64(self, address: int, mode: str = "heap") -> int:
        return int.from_bytes(self._peek_mode(address, 8, mode), "little", signed=True)

    def read_f32(self, address: int, mode: str = "heap") -> float:
        import struct

        raw = self._peek_mode(address, 4, mode)
        return struct.unpack("<f", raw)[0]

    def read_f64(self, address: int, mode: str = "heap") -> float:
        import struct

        raw = self._peek_mode(address, 8, mode)
        return struct.unpack("<d", raw)[0]

    def read_c_string(self, address: int, max_len: int = 256, mode: str = "heap") -> str:
        raw = self._peek_mode(address, max_len, mode)
        if b"\x00" in raw:
            raw = raw.split(b"\x00", 1)[0]
        for encoding in ("utf-8", "utf-16-le", "shift_jis"):
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue
        return raw.hex()

    def read_c_string16(self, address: int, max_len: int = 256, mode: str = "heap") -> str:
        if max_len % 2 == 1:
            max_len += 1
        raw = self._peek_mode(address, max_len, mode)
        end = None
        for i in range(0, len(raw) - 1, 2):
            if raw[i] == 0 and raw[i + 1] == 0:
                end = i
                break
        if end is not None:
            raw = raw[:end]
        try:
            return raw.decode("utf-16-le")
        except UnicodeDecodeError:
            return raw.hex()

    def read_string_len(self, address: int, length: int, mode: str = "heap") -> str:
        raw = self._peek_mode(address, length, mode)
        for encoding in ("utf-8", "utf-16-le", "shift_jis"):
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue
        return raw.hex()

    def write_u32(self, address: int, value: int, mode: str = "heap") -> None:
        self._poke_mode(address, int(value).to_bytes(4, "little", signed=False), mode)

    def write_i32(self, address: int, value: int, mode: str = "heap") -> None:
        self._poke_mode(address, int(value).to_bytes(4, "little", signed=True), mode)

    def write_f32(self, address: int, value: float, mode: str = "heap") -> None:
        import struct

        self._poke_mode(address, struct.pack("<f", float(value)), mode)

    def write_f64(self, address: int, value: float, mode: str = "heap") -> None:
        import struct

        self._poke_mode(address, struct.pack("<d", float(value)), mode)

    def write_bytes(self, address: int, data: bytes, mode: str = "heap") -> None:
        self._poke_mode(address, data, mode)

    def _peek_mode(self, address: int, size: int, mode: str) -> bytes:
        if mode == "main":
            return self.peek_main(address, size)
        if mode == "absolute":
            return self.peek_absolute(address, size)
        return self.peek(address, size)

    def _poke_mode(self, address: int, data: bytes, mode: str) -> None:
        if mode == "main":
            self.poke_main(address, data)
            return
        if mode == "absolute":
            self.poke_absolute(address, data)
            return
        self.poke(address, data)
