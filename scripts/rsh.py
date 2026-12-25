import socket, sys, time, re, os

HOST = "192.168.0.106"
PORT = 2345

def strip_iac(b):
    out = bytearray(); i = 0
    while i < len(b):
        if b[i] == 255 and i + 2 < len(b):
            i += 3
            continue
        out.append(b[i]); i += 1
    return bytes(out).decode("utf-8", "replace")

class R:
    def __init__(self, host=HOST, port=PORT, timeout=10):
        self.s = socket.create_connection((host, port), timeout)
        self.s.settimeout(3)
        self.buf = b""
        self.drain(1.5)

    def drain(self, sec):
        end = time.time() + sec
        while time.time() < end:
            try:
                d = self.s.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return False
            if not d:
                return False
            self.buf += d
        return True

    def run(self, c, wait=25):
        self.buf = b""
        self.s.sendall(c.encode() + b"\r\n")
        self.s.sendall(b"echo @@E@@\r\n")
        end = time.time() + wait
        while time.time() < end:
            self.drain(0.6)
            if b"@@E@@" in self.buf:
                break
        t = strip_iac(self.buf).replace("\r", "")
        lines = []
        for l in t.split("\n"):
            ls = l.strip()
            if not ls or "@@E@@" in ls:
                continue
            if ls.startswith("root@mstarnapoli") or ls == c.strip():
                continue
            lines.append(l.rstrip())
        return "\n".join(lines)

    def close(self):
        try:
            self.s.close()
        except Exception:
            pass

if __name__ == "__main__":
    r = R()
    for c in sys.argv[1:]:
        print("#### " + c[:90])
        print(r.run(c))
        print()
    r.close()
