import os
import sys
import socket
import time
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sh_tool import HOST, PORT


def fetch(remote_path, local_path, timeout=120):
    nonce = hashlib.md5(str(time.time()).encode()).hexdigest()[:10].encode()
    mark = b"__FETCHEND_" + nonce + b"__"
    cmd = ("busybox cat %s 2>/dev/null; echo __FETCHEND_%s__\n" %
           (remote_path, nonce.decode()))
    s = socket.create_connection((HOST, PORT), 5)
    s.settimeout(2.0)
    buf = bytearray()
    try:
        s.sendall(cmd.encode())
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                d = s.recv(262144)
                if not d:
                    break
                buf += d
                p = buf.find(mark)
                if p >= 0:
                    data = bytes(buf[:p])
                    with open(local_path, "wb") as f:
                        f.write(data)
                    return len(data)
            except socket.timeout:
                continue
        raise IOError("timeout fetching %s (%d bytes)" % (remote_path, len(buf)))
    finally:
        try:
            s.close()
        except Exception:
            pass


if __name__ == "__main__":
    remote = sys.argv[1]
    local = sys.argv[2]
    os.makedirs(os.path.dirname(os.path.abspath(local)), exist_ok=True)
    n = fetch(remote, local)
    print("fetched", remote, "->", local, n, "bytes, md5", hashlib.md5(open(local, "rb").read()).hexdigest())
