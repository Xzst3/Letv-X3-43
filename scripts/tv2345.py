import socket, time, re, sys

HOST = "192.168.0.106"
PORT = 2345
SENT = "@@@D2@@@"


def strip_iac(b):
    out = bytearray()
    i = 0
    while i < len(b):
        if b[i] == 255 and i + 2 < len(b):
            i += 3
            continue
        out.append(b[i])
        i += 1
    return bytes(out)


def clean(raw, cmd):
    t = strip_iac(raw).decode("utf-8", "replace")
    t = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", t)
    t = t.replace("\x08", "").replace("\r", "")
    lines = []
    for ln in t.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if SENT in s:
            continue
        if s.startswith("root@mstarnapoli") or s.startswith("u0_a23@mstarnapoli"):
            continue
        if s == cmd.strip():
            continue
        if cmd[:40] in s:
            continue
        lines.append(s)
    return "\n".join(lines)


def run(cmd, wait=20.0, timeout=6.0):
    s = socket.create_connection((HOST, PORT), timeout)
    s.settimeout(0.4)
    buf = b""
    end = time.time() + 1.5
    while time.time() < end:
        try:
            d = s.recv(65536)
        except socket.timeout:
            continue
        except OSError:
            break
        if not d:
            break
        buf += d
    buf = b""
    s.sendall(cmd.encode() + b"\r\n")
    s.sendall(("echo " + SENT + "\r\n").encode())
    end = time.time() + wait
    while time.time() < end:
        try:
            d = s.recv(65536)
        except socket.timeout:
            continue
        except OSError:
            break
        if not d:
            break
        buf += d
        if SENT.encode() in buf:
            break
    s.close()
    return clean(buf, cmd)


if __name__ == "__main__":
    for c in sys.argv[1:]:
        print("### " + c)
        print(run(c))
