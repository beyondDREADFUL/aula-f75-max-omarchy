"""The keyboard over its two transports, behind one interface.

Cable (0c45:800a): 64-byte feature reports on interface 3, framed as
    04 18 | 04 <cmd> 00*6 <n> | n data packets | 04 02 | 04 f0 (apply)
Each packet is echoed; command packets come back with byte 3 set to 01 when accepted.
LCD images go as 4096-byte output reports on interface 2.

Dongle (05ac:024f, interface 3): an Apple id that other devices also use, so the node must
also carry the product string "2.4G Dongle" and the vendor usage page 0xFF60. 32-byte
output reports [cmd, len, offset, data..., checksum = sum of bytes 0-30], answered by
input reports that can lag several messages.

Every opened keyboard holds an exclusive lock, so the accent controller, f75ctl and music
mode never interleave packets (interleaving corrupts transactions).
"""
from __future__ import annotations

import errno
import fcntl
import os
import stat
import time
from pathlib import Path

from . import hidraw, lighting
from .layout import KEYS, SLOTS
from .lcd import CHUNK

WIRED = (0x0C45, 0x800A)
DONGLE = (0x05AC, 0x024F)
DONGLE_NAME, DONGLE_PAGE = "2.4G Dongle", 0xFF60   # USB product string, interface-3 usage page
CMD_IFACE, SCREEN_IFACE = 3, 2

PACKET_DELAY = 0.035   # vendor cmd_delaytime; the reply is read after it
FRAME_DELAY = 0.003    # per live-frame packet: without it acks come back 00/ff and the
                       # display freezes after a few seconds (Linux)
CHUNK_DELAY = 0.15     # the vendor app sends one LCD chunk about every 160 ms
TABLE_DELAY = 0.025    # between LED-table pages
FAST_DELAY = 0.004     # an effect sent at this pacing fits between two live frames (seen:
                       # no flash); the keyboard accepts it, though 04 f0 may not ack yet. A
                       # colour table and its effect take 83 ms (read back: correct)
RETRY_DELAY = 0.5      # before repeating a rejected transaction
RETRY_TIME = 6.0       # no new try after this long. A half-sent transaction makes the keyboard
                       # reject everything for about 2.2 s; the slowest recovery took 3.5 s
RADIO_TRIES = 3        # the dongle: 1-2 % of the replies get lost
RADIO_WAIT = 0.7       # a reply takes 22 ms, or 0.4 s when the keyboard was idle
MAX_LOST_FRAMES = 40   # live frames lost in a row before giving up (2 s at 20 fps)
# a packet the keyboard stalled or didn't answer; unplugging gives ENODEV or EIO instead
TRANSIENT = (errno.EPIPE, errno.ETIMEDOUT)


class NotFound(RuntimeError):
    pass


class Busy(RuntimeError):
    pass


class Rejected(RuntimeError):
    pass


class Unsupported(RuntimeError):
    pass


def settings_block(sleep: int, debounce: int) -> bytes:
    """The 16-byte settings block: sleep timer code 0-3 (never, 1, 5, 30 min) and debounce
    level 1-5. Bytes 2-5 (Win lock, Alt+F4, Alt+Tab, Fn switch) are ignored by firmware 106,
    so they stay 0."""
    if sleep not in range(4):
        raise ValueError(f"sleep code {sleep} is not in 0-3")
    if debounce not in range(1, 6):
        raise ValueError(f"debounce {debounce} is not in 1-5")
    block = bytearray(16)
    block[1] = 0x01
    block[6] = sleep
    block[8] = debounce
    block[14:16] = b"\xaa\x55"
    return bytes(block)


def lock_path() -> Path:
    """One path for the session (widget, hooks, music) and the systemd service, which has
    no XDG_RUNTIME_DIR but does set HOME."""
    return Path.home() / ".local/state/omarchy/aula-f75/device.lock"


def _lock(timeout: float) -> int:
    path = lock_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = os.stat(path.parent, follow_symlinks=False)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022:
        raise OSError(f"refusing the keyboard lock: {path.parent} must be a directory owned "
                      f"by uid {os.getuid()} and not writable by group or others")
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    deadline = time.monotonic() + timeout
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            if time.monotonic() >= deadline:
                os.close(fd)
                raise Busy("another program is using the keyboard")
            time.sleep(0.05)


class Keyboard:
    """Common interface. Methods a transport can't do raise Unsupported."""
    transport = ""

    def __init__(self, path: str, lock_fd: int):
        self.dev = hidraw.Device(path)
        self.path = path
        self._lock_fd = lock_fd

    def close(self) -> None:
        self.dev.close()
        if self._lock_fd >= 0:
            os.close(self._lock_fd)        # releases the lock
            self._lock_fd = -1

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _no(self, what):
        raise Unsupported(f"{what} is not available over the {self.transport} connection")

    def light(self, effect: lighting.Effect, fast: bool = False) -> None: self._no("lighting")
    def key_colors(self, table: bytes, brightness: int = 5, fast: bool = False) -> None:
        self._no("per-key colour")
    def write_layer(self, table: bytes, fn_layer: bool = False) -> None: self._no("remapping")
    def write_macros(self, blob: bytes) -> None: self._no("macros")
    def set_clock(self, payload: bytes) -> None: self._no("the LCD clock")
    def upload_image(self, blob: bytes, frames: int, progress=None) -> None: self._no("the LCD")
    def frame(self, colors: dict[int, tuple[int, int, int]]) -> None: self._no("live frames")
    def read_table(self) -> list[tuple[int, int, int, int]]: self._no("LED read-back")
    def battery(self) -> int: self._no("the battery level")
    def settings(self, sleep: int, debounce: int) -> None: self._no("keyboard settings")
    def reset(self, factory: bool = False) -> None: self._no("reset")


class Wired(Keyboard):
    transport = "wired"
    _lost_frames = 0

    @staticmethod
    def _io(call, *args):
        """A report exchange; a packet the keyboard didn't take counts as rejected, so the
        transaction around it is retried."""
        try:
            return call(*args)
        except OSError as exc:
            if exc.errno in TRANSIENT:
                raise Rejected(f"keyboard did not answer ({exc.strerror})") from exc
            raise

    @staticmethod
    def _retry(transaction):
        # the keyboard occasionally rejects a transaction, e.g. right after a large write, one
        # of its own Fn keys or a transaction that was cut off
        deadline = time.monotonic() + RETRY_TIME
        while True:
            try:
                return transaction()
            except Rejected:
                if time.monotonic() + RETRY_DELAY >= deadline:
                    raise
                time.sleep(RETRY_DELAY)

    def _send(self, payload, check=True, delay=PACKET_DELAY) -> bytes:
        self._io(self.dev.set_feature, payload)
        time.sleep(delay)
        reply = self._io(self.dev.get_feature)
        if check and (reply[:2] != bytes(payload[:2]) or reply[3] != 1):
            raise Rejected(f"keyboard rejected {bytes(payload[:2]).hex(' ')} "
                           f"(reply {reply[:8].hex(' ')})")
        return reply

    def _fast(self, cmd: int, data: bytes) -> None:
        """A transaction at live-frame pacing, without retries: only the packets around the
        data are checked, and reading back the others would take too long."""
        def write(payload):
            self._io(self.dev.set_feature, payload)
            time.sleep(FAST_DELAY)
        n = (len(data) + 63) // 64
        self._send([0x04, 0x18], delay=FAST_DELAY)
        self._send([0x04, cmd, 0, 0, 0, 0, 0, 0, n], delay=FAST_DELAY)
        for i in range(n):
            write(data[i * 64:(i + 1) * 64])
        self._send([0x04, 0x02], delay=FAST_DELAY)
        write([0x04, 0xF0])

    def transaction(self, cmd: int, data: bytes = b"", apply: bool = True, begin: int = 0x18):
        def once():
            n = (len(data) + 63) // 64
            self._send([0x04, begin])
            self._send([0x04, cmd, 0, 0, 0, 0, 0, 0, n])
            for i in range(n):
                self._send(data[i * 64:(i + 1) * 64], check=False)
            self._send([0x04, 0x02])
            if apply:
                self._send([0x04, 0xF0])
        self._retry(once)

    def light(self, effect, fast=False):
        """fast: live-frame pacing, for use during a transition (see transition.py)."""
        (self._fast if fast else self.transaction)(0x13, effect.payload())

    def key_colors(self, table, brightness=5, fast=False):
        (self._fast if fast else self.transaction)(0x23, table)
        self.light(lighting.pattern(brightness), fast=fast)

    def write_layer(self, table, fn_layer=False):
        self.transaction(0x27 if fn_layer else 0x11, table)

    def write_macros(self, blob):
        if len(blob) > 255 * 64:         # the header counts packets in one byte
            raise ValueError("the macros are too long for the keyboard")
        self.transaction(0x15, blob, apply=False, begin=0x19)

    def set_clock(self, payload):
        self.transaction(0x28, payload, apply=False)

    def settings(self, sleep, debounce):
        # the data packet is not read back: the keyboard then rejects the end packet
        block = settings_block(sleep, debounce)
        data = bytearray(64)
        data[0:14] = block[0:14]
        data[62:64] = block[14:16]

        def once():
            self._send([0x04, 0x18])
            self._send([0x04, 0x17, 0x01, 0, 0, 0, 0, 0, 1])
            time.sleep(PACKET_DELAY)
            self._io(self.dev.set_feature, bytes(data))
            time.sleep(PACKET_DELAY)
            # the end reply carries the sum of the data packet and the packet count
            reply = self._send([0x04, 0x02])
            if reply[4] != (sum(data) & 0xFF) or reply[5] != 1:
                raise Rejected(f"keyboard did not take the settings (reply "
                               f"{reply[:6].hex(' ')})")
        self._retry(once)

    # --dry-run replaces these two
    def _screen_path(self):
        return hidraw.find(*WIRED, SCREEN_IFACE)

    def _open_screen(self, path):
        return hidraw.Device(path)

    def upload_image(self, blob, frames, progress=None):
        chunks = len(blob) // CHUNK
        path = self._screen_path()
        if not path:
            raise NotFound(f"screen interface {SCREEN_IFACE} not found")
        self._retry(lambda: self._send([0x04, 0x18]))
        self._send([0x04, 0x72, frames, 0, 0, 0, 0, 0, chunks & 0xFF, chunks >> 8])
        screen = self._open_screen(path)
        try:
            for i in range(chunks):
                screen.write(blob[i * CHUNK:(i + 1) * CHUNK])
                if progress:
                    progress(i + 1, chunks)
                time.sleep(CHUNK_DELAY)
        finally:
            screen.close()
        self._send([0x04, 0x02])

    def frame(self, colors):
        """One live frame: {slot: rgb}, stored raw (see lighting.calibrate). It shows only
        while frames keep arriving; the effect returns when they stop. The host must read
        the ack after the header and after 04 02 or the keyboard stops taking frames. A packet
        the keyboard stalls (an occasional EPIPE) costs only this frame, unless it goes on."""
        blob = bytearray(512)
        for k, (slot, rgb) in enumerate(sorted(colors.items())[:128]):
            blob[k * 4:k * 4 + 4] = bytes([slot, *rgb])
        pkts = ([[0x04, 0x20, 0, 0, 0, 0, 0, 0, 8]] + [blob[i:i + 64] for i in range(0, 512, 64)]
                + [[0x04, 0x02]])
        lost = None
        for n, p in enumerate(pkts):
            try:
                self.dev.set_feature(p)
                time.sleep(FRAME_DELAY)
                if n in (0, len(pkts) - 1):
                    self.dev.get_feature()
            except OSError as exc:
                if exc.errno == errno.ETIMEDOUT:     # 5 s a packet: don't go on to the next
                    raise Rejected(f"keyboard did not answer ({exc.strerror})") from exc
                if exc.errno != errno.EPIPE:
                    raise
                lost = exc           # still send the rest: the keyboard waits for it
                time.sleep(0.02)
        self._lost_frames = self._lost_frames + 1 if lost else 0
        if self._lost_frames >= MAX_LOST_FRAMES:
            raise lost

    def read_table(self, pages: int = SLOTS * 4 // 64):
        """The live LED table as [(slot, r, g, b)], first `pages` 64-byte pages (16 slots
        each)."""
        def once():
            self._send([0x04, 0x18])
            self._send([0x04, 0xF5, 0, 0, 0, 0, 0, 0, pages])
            raw = bytearray()
            for _ in range(pages):
                time.sleep(TABLE_DELAY)
                raw += self._io(self.dev.get_feature)
            self._send([0x04, 0x02])
            return [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4)]
        return self._retry(once)


class Dongle(Keyboard):
    transport = "wireless"

    @staticmethod
    def _message(cmd, offset, data, length=None):
        msg = bytearray(32)
        msg[0:3] = bytes([cmd, len(data) if length is None else length, offset])
        msg[3:3 + len(data)] = data
        msg[31] = sum(msg[:31]) & 0xFF
        return bytes(msg)

    def _send(self, cmd, offset, data, length=None):
        self.dev.write(self._message(cmd, offset, data, length))
        # acks come back over the radio and lag a few messages behind: check status only
        self._check(self.dev.read(33, 0.1))
        time.sleep(0.02)

    @staticmethod
    def _check(reply):
        if reply and reply[0] == 0x03 and len(reply) < 4:
            raise Rejected(f"short reply from the dongle ({reply.hex(' ')})")
        if reply and reply[0] == 0x03 and reply[3]:
            raise Rejected(f"keyboard rejected key {reply[2]} (reply {reply[:4].hex(' ')})")

    def _drain(self):
        # drop stale replies, but not forever: a chattering dongle must not hang us
        deadline = time.monotonic() + 1
        for _ in range(64):
            if time.monotonic() >= deadline or not self.dev.read(33, 0.05):
                break

    def _send_chunks(self, cmd, buf, total):
        """buf as 28-byte chunks [cmd, len, chunk number, data]; the last chunk's len covers
        only up to total, but (like the vendor app) all 28 bytes are sent."""
        for n in range((total + 27) // 28):
            self._send(cmd, n, buf[n * 28:(n + 1) * 28], length=min(28, total - n * 28))

    def light(self, effect, fast=False):
        msg = self._message(0x05, 0, effect.payload())
        self._drain()
        for _ in range(RADIO_TRIES):
            self.dev.write(msg)
            deadline = time.monotonic() + RADIO_WAIT
            while (left := deadline - time.monotonic()) > 0:
                reply = self.dev.read(33, left)
                self._check(reply)
                if reply and reply[:2] == msg[:2]:     # not 05 a6, seen when unplugging
                    return
        # the dongle takes the command either way. If the keyboard answers another question it
        # is there, and only its replies to this one are missing
        try:
            self.battery()
        except Rejected as exc:
            raise NotFound("the keyboard is not answering over 2.4G; is it on and switched "
                           "to 2.4G?") from exc

    def key_colors(self, table, brightness=5, fast=False):
        self._send_chunks(0x14, table, len(table))
        self.light(lighting.pattern(brightness))

    def write_layer(self, table, fn_layer=False):
        if fn_layer:
            self._no("the Fn layer")
        # one key at a time; an all-zero entry means "default", which the dongle takes as
        # the key's own usage (as the vendor app does to restore a key)
        for slot, usage in KEYS.values():
            entry = table[slot * 4:slot * 4 + 4]
            if any(entry):
                self._send(0x03, slot, entry)
            elif usage is not None:          # Fn has no usage to restore
                self._send(0x03, slot, bytes([2, 0, usage, 0]))

    def write_macros(self, blob):
        # same blob as the cable; size = used bytes plus one spare chunk, padded to whole
        # 28-byte chunks with aa 55 at the very end
        used = len(blob[:-2].rstrip(b"\0"))
        total = used + 28
        if total > 256 * 28:             # chunks are numbered in one byte
            raise ValueError("the macros are too long for the dongle; use the USB cable")
        buf = bytearray((total + 27) // 28 * 28)
        buf[:used] = blob[:used]
        buf[-2:] = b"\xaa\x55"
        self._send_chunks(0x09, bytes(buf), total)

    def settings(self, sleep, debounce):
        self._send(0x07, 0, settings_block(sleep, debounce))

    def reset(self, factory=False):
        # 1F clears the remaps; 0F also clears the lighting and the settings
        self._send(0x0F if factory else 0x1F, 0, b"")

    def battery(self):
        self._drain()
        self.dev.write(bytes([0x20, 0x01]).ljust(32, b"\0"))
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            r = self.dev.read(33, 0.3)
            if r and r[:2] == b"\x20\x01":
                if len(r) < 4:
                    raise Rejected(f"short reply from the dongle ({r.hex(' ')})")
                if not 0 < r[3] <= 100:
                    raise Rejected("keyboard did not report a level; is it switched to 2.4G?")
                return r[3]
        raise Rejected("no answer from the dongle; is the keyboard on and in 2.4G mode?")


def present() -> dict[str, str]:
    """{"wired": path, "wireless": path} for the transports that are plugged in."""
    found = {}
    if path := hidraw.find(*WIRED, CMD_IFACE):
        found["wired"] = path
    if path := hidraw.find(*DONGLE, CMD_IFACE, DONGLE_NAME, DONGLE_PAGE):
        found["wireless"] = path
    return found


def open_keyboard(prefer: str = "auto", lock_timeout: float = 15.0) -> Keyboard:
    """The keyboard over the cable if it is enumerated (as the hardware itself prefers),
    else over the dongle; prefer="wireless" or "wired" picks one when both are present,
    e.g. "wireless" when the cable is only charging. Waits up to lock_timeout for the lock."""
    found = present()
    order = ["wireless", "wired"] if prefer == "wireless" else ["wired", "wireless"]
    if prefer in ("wired", "wireless") and prefer in found:
        order = [prefer]
    for transport in order:
        if transport in found:
            fd = _lock(lock_timeout)
            try:
                cls = Wired if transport == "wired" else Dongle
                return cls(found[transport], fd)
            except Exception:
                os.close(fd)
                raise
    raise NotFound("keyboard not found: plug in the cable or the 2.4G dongle")
