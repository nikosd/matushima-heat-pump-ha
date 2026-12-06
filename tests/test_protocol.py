"""Frame parsing and command building."""
import struct

from custom_components.matushima_heat_pump.protocol import build_command, build_write, crc16_modbus, extract_frames

from .conftest import DEV, MAC, build_frame


def test_crc16_modbus_reference():
    # Standard check value for CRC-16/MODBUS
    assert crc16_modbus(b"123456789") == 0x4B37


def test_extract_frames_with_noise_and_split():
    frame = build_frame(1, [1.5, -30.0, 230.0])
    buf = bytearray(b"\x00\x13garbage" + frame[:10])
    assert extract_frames(buf) == []
    buf += frame[10:] + build_frame(2, [0.0, 1.0])
    frames = extract_frames(buf)
    assert [(t, v) for t, v, _d, _m in frames] == [(1, [1.5, -30.0, 230.0]), (2, [0.0, 1.0])]
    assert frames[0][2] == DEV and frames[0][3] == MAC
    assert buf == bytearray()


def test_extract_frames_rejects_bad_crc():
    frame = bytearray(build_frame(1, [1.0, 2.0]))
    frame[20] ^= 0xFF
    assert extract_frames(bytearray(frame) + build_frame(2, [3.0])) == [(2, [3.0], DEV, MAC)]


def test_build_write_layout():
    frame = build_write(DEV, MAC, 0, 1.0)
    assert frame[:2] == b"\x55\xaa" and frame[-1] == 0x3A
    assert frame[2] == DEV and frame[3:9] == MAC and frame[9] == 0x01
    assert struct.unpack_from("<H", frame, 10)[0] == 7
    assert frame[12] == 0x05
    assert struct.unpack_from("<Hf", frame, 13) == (0, 1.0)
    assert struct.unpack_from("<H", frame, len(frame) - 3)[0] == crc16_modbus(frame[2:-3])
    assert len(frame) == 22


def test_build_ack_has_no_payload():
    frame = build_command(DEV, MAC, 0x03)
    assert len(frame) == 16 and frame[12] == 0x03
