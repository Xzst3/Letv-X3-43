import socket, time, re, sys

HOST = "192.168.1.96"
PORT = 23456

class Shell:
    def __init__(self, host=HOST, port=PORT):
        self.s = socket.create_connection((host, port), 5)
        self.s.settimeout(0.3)
        time.sleep(0.2)
    def run(self, cmd, wait=4.0):
        mark = "@@D2@@"
        self.s.sendall(cmd.encode("utf-8", "replace") + b"\n")
        time.sleep(0.15)
        self.s.sendall(("echo " + mark + "\n").encode())
        buf = b""
        end = time.time() + wait
        pat = re.compile(rb"(?:^|\n)@@D2@@\r?\n")
        while time.time() < end:
            try:
                d = self.s.recv(65536)
                if not d: break
                buf += d
                if pat.search(buf): break
            except socket.timeout:
                pass
        out = pat.sub(b"", buf, count=1).decode("utf-8", "replace")
        # drop the echoed command first line if present
        lines = out.splitlines()
        if lines and lines[0].strip() == cmd.splitlines()[0].strip():
            lines = lines[1:]
        return "\n".join(lines)
    def close(self):
        try: self.s.close()
        except Exception: pass

if __name__ == "__main__":
    sh = Shell()
    for c in sys.argv[1:]:
        print("### " + c)
        print(sh.run(c))
    sh.close()
