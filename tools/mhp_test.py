#!/usr/bin/env python3
"""Matushima MHP (Amitime) local test over the USR-C210 Socket A (TCP 8899).

Read only (default):   python3 mhp_test.py <module-ip>
Standby:               python3 mhp_test.py <module-ip> --set-power 0
On:                    python3 mhp_test.py <module-ip> --set-power 1

Only p000 (power) can be written. Standard library only.
"""
import argparse, os, socket, struct, subprocess, sys, time

LIVE_NAMES = {2: "outdoor? (#1)", 4: "water A", 5: "water (#3)", 6: "water inlet?",
              7: "water (#9)", 8: "water (#4)", 53: "voltage V", 54: "current A (#11)",
              55: "compressor Hz?", 64: "#14", 65: "#15 discharge?", 66: "#16",
              69: "#18", 70: "#19"}

def crc16(data):
    c = 0xFFFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c

def frames(sock):
    buf = bytearray()
    while True:
        chunk = sock.recv(4096)
        if not chunk:
            raise ConnectionError("socket closed")
        buf += chunk
        while True:
            s = buf.find(b"\xaa\x55")
            if s < 0:
                del buf[:-1]
                break
            del buf[:s]
            if len(buf) < 15:
                break
            total = struct.unpack_from("<H", buf, 10)[0] + 15
            if total > 4096:
                del buf[:2]
                continue
            if len(buf) < total:
                break
            f = bytes(buf[:total]); del buf[:total]
            if f[-1] != 0x3A or crc16(f[2:-3]) != struct.unpack_from("<H", f, total - 3)[0]:
                print("  (bad frame skipped)")
                continue
            body = f[15:-3]
            yield f[12], f[2], f[3:9], struct.unpack(f"<{len(body)//4}f", body)

def build_write(dev, mac, index, value):
    body = bytes([dev]) + mac + b"\x01" + struct.pack("<HB", 7, 0x05) + struct.pack("<Hf", index, value)
    return b"\x55\xaa" + body + struct.pack("<H", crc16(body)) + b"\x3a"

class NcConn:
    """Fallback when macOS blocks Python from the local network: talk through the system nc."""
    def __init__(self, host, port):
        self.p = subprocess.Popen(["nc", host, str(port)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    def recv(self, n):
        return os.read(self.p.stdout.fileno(), n)
    def sendall(self, data):
        self.p.stdin.write(data); self.p.stdin.flush()

def connect(host, port):
    try:
        return socket.create_connection((host, port), timeout=90)
    except OSError as e:
        print(f"direct connection failed ({e}), using nc instead")
        return NcConn(host, port)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host"); ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--set-power", type=int, choices=[0, 1])
    a = ap.parse_args()
    sock = connect(a.host, a.port)
    print(f"connected to {a.host}:{a.port}, waiting for frames (up to ~60 s)...")
    live = settings = None
    gen = frames(sock)
    for ftype, dev, mac, vals in gen:
        if ftype == 1 and live is None:
            live = vals
            print(f"live frame: dev=0x{dev:02x} mac={mac.hex(':')} values={len(vals)}")
            for i, n in LIVE_NAMES.items():
                print(f"  f{i:<3} {vals[i]:8.1f}  {n}")
        elif ftype == 2 and settings is None:
            settings = vals
            print(f"settings frame: values={len(vals)}  p000 (power) = {vals[0]:.0f}")
        if live and settings:
            break
    if a.set_power is None:
        return
    cmd = build_write(dev, mac, 0, float(a.set_power))
    print(f"sending p000={a.set_power}: {cmd.hex(' ')}")
    sock.sendall(cmd)
    deadline = time.time() + 20
    for ftype, dev, mac, vals in gen:
        if ftype == 2:
            print(f"settings frame: p000 = {vals[0]:.0f}")
            if vals[0] == a.set_power:
                print("OK: the pump accepted the command. Check the controller display.")
                return
        if time.time() > deadline:
            break
    print("No confirmation within 20 s: the pump did not accept the command (or did not report it).")
    sys.exit(1)

if __name__ == "__main__":
    main()
