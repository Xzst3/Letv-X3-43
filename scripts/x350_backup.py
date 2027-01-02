import os
import sys
import time
import socket
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sh_tool import Shell, HOST, PORT

D = "/data/data/com.stv.shellserver/files"
USB_DIR = "/mnt/usb/sda1/X3-50_backup_20270102"
TAR_NAME = "x350_system_backup.tar"
TAR_TV = USB_DIR + "/" + TAR_NAME
LOCAL_DIR = os.path.join(HERE, "x350_backup_20270102")
LOCAL_TAR = os.path.join(LOCAL_DIR, TAR_NAME)
CHUNK_MB = 16


def run(cmd, wait=10.0, host=HOST, port=PORT):
    sh = Shell(host=host, port=port)
    try:
        return sh.run(cmd, wait=wait)
    finally:
        sh.close()


def phase_list():
    fmt = ("system\\ntvservice\\ntvconfig\\ntvdatabase\\ntvcustomer\\nfactory\\n"
           "default.prop\\nfile_contexts\\nseapp_contexts\\nselinux_version\\nsepolicy\\n"
           "service_contexts\\nueventd.monaco.rc\\nueventd.rc\\nproperty_contexts\\nlogo-ad\\n")
    cmd = ("mkdir -p %s; busybox printf '%s' > %s/include_list.txt; "
           "pm list packages -f 2>/dev/null | busybox grep '/data/app/' | "
           "busybox sed 's/^package://; s/=.*//; s#^/##' >> %s/include_list.txt; "
           "busybox wc -l %s/include_list.txt; echo ---; "
           "busybox cat %s/include_list.txt" % (D, fmt, D, D, D, D))
    print(run(cmd, wait=15))


def phase_check():
    cmd = ("while read p; do [ -r \"/$p\" ] || echo NO_READ \"/$p\"; done < %s/include_list.txt; "
           "echo CHECK_DONE" % D)
    print(run(cmd, wait=15))


def phase_tar():
    cmd = ("rm -f %s %s/tar_err.log; "
           "busybox tar -cf %s -C / -T %s/include_list.txt 2>%s/tar_err.log; "
           "echo RC=$?; busybox ls -l %s; echo ---ERR---; "
           "busybox cat %s/tar_err.log; echo ---END---" % (
               TAR_TV, D, TAR_TV, D, D, USB_DIR, D))
    print(run(cmd, wait=900))


def _fetch_chunk(index, nonce):
    """Fetch bytes [index*CHUNK_MB MB, +CHUNK_MB] of TAR_TV raw over shell."""
    mark = ("__FCH_%s_%d__" % (nonce, index)).encode()
    skip = index * CHUNK_MB
    cmd = ("busybox dd if=%s bs=1048576 skip=%d count=%d 2>/dev/null; echo %s\n"
           % (TAR_TV, skip, CHUNK_MB, mark.decode()))
    s = socket.create_connection((HOST, PORT), 5)
    s.settimeout(2.0)
    try:
        s.sendall(cmd.encode())
        buf = bytearray()
        deadline = time.time() + 120
        while time.time() < deadline:
            try:
                d = s.recv(262144)
                if not d:
                    break
                buf += d
                p = buf.find(mark)
                if p >= 0:
                    # marker may be followed by CR/LF; data is everything before p
                    # strip optional trailing newline printed by echo? echo prints mark+\n
                    return bytes(buf[:p])
            except socket.timeout:
                continue
        raise IOError("timeout waiting chunk %d (got %d bytes)" % (index, len(buf)))
    finally:
        try:
            s.close()
        except Exception:
            pass


def phase_fetch():
    os.makedirs(LOCAL_DIR, exist_ok=True)
    sz_out = run("busybox stat -c %%s %s" % TAR_TV, wait=5).strip()
    size = int(sz_out.split()[0])
    print("TV tar size:", size, "bytes (%.1f MB)" % (size / 1048576.0))
    chunk_bytes = CHUNK_MB * 1024 * 1024
    nchunks = (size + chunk_bytes - 1) // chunk_bytes
    nonce = hashlib.md5(str(time.time()).encode()).hexdigest()[:10]
    done = 0
    t0 = time.time()
    with open(LOCAL_TAR, "wb") as f:
        for i in range(nchunks):
            want = min(chunk_bytes, size - done)
            ok = False
            for attempt in range(5):
                try:
                    data = _fetch_chunk(i, nonce)
                    if len(data) != want:
                        raise IOError("chunk %d len %d != want %d" % (i, len(data), want))
                    f.write(data)
                    f.flush()
                    done += len(data)
                    ok = True
                    break
                except Exception as e:
                    print("chunk %d attempt %d failed: %s" % (i, attempt + 1, e))
                    time.sleep(2)
            if not ok:
                raise SystemExit("give up at chunk %d, done=%d" % (i, done))
            if (i + 1) % 8 == 0 or i == nchunks - 1:
                el = time.time() - t0
                print("  %d/%d chunks, %.1f/%.1f MB, %.1f MB/s, %.0fs" % (
                    i + 1, nchunks, done / 1048576.0, size / 1048576.0,
                    done / 1048576.0 / el if el else 0, el))
    print("downloaded:", LOCAL_TAR, os.path.getsize(LOCAL_TAR))
    h = hashlib.sha256()
    with open(LOCAL_TAR, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    print("local sha256:", h.hexdigest())
    print("TV sha256:   ", run("busybox sha256sum %s" % TAR_TV, wait=180).strip())


def phase_meta():
    meta_dir = os.path.join(LOCAL_DIR, "meta")
    os.makedirs(meta_dir, exist_ok=True)
    items = [
        ("id.txt", "id"),
        ("uname.txt", "busybox uname -a"),
        ("getprop.txt", "getprop"),
        ("df.txt", "df"),
        ("mount.txt", "mount"),
        ("ps.txt", "busybox ps"),
        ("pm_packages.txt", "pm list packages -f 2>/dev/null"),
        ("root_ls.txt", "ls -la / 2>&1"),
        ("system_ls.txt", "ls -la /system 2>&1"),
        ("usb_ls.txt", "ls -la %s 2>&1" % USB_DIR),
        ("date.txt", "date; busybox uptime"),
    ]
    for fn, cmd in items:
        try:
            out = run(cmd, wait=10)
        except Exception as e:
            out = "ERROR: %s" % e
        with open(os.path.join(meta_dir, fn), "w", encoding="utf-8", errors="replace") as f:
            f.write(out)
        print("meta:", fn, len(out), "chars")


def phase_verify():
    import base64
    cmd = ("rm -f %s/.writetest; "
           "busybox tar -tf %s 2>%s/vlist_err.log | busybox wc -l; "
           "echo ---VLIST_ERR---; busybox cat %s/vlist_err.log; "
           "echo ---SHA---; busybox sha256sum %s > %s/x350_system_backup.tar.sha256; busybox cat %s/x350_system_backup.tar.sha256" % (
               USB_DIR, TAR_TV, D, D, TAR_TV, USB_DIR, USB_DIR))
    print(run(cmd, wait=300))
    readme = """乐视 X3-50 系统备份说明
备份时间: 2027-01-02
设备: Letv X3-50, Android 5.0.1, 内核 3.10.23, 固件 V2301RCN02C080080B06141S
方式: 普通用户权限 (uid 10014) 文件级打包, 未 root

归档: x350_system_backup.tar (1151136768 字节)
位置: 电视 U盘 /mnt/usb/sda1/X3-50_backup_20270102/

包含内容:
- /system (除下列无权限文件)
- /tvservice
- /tvconfig (除 lost+found)
- /tvdatabase (除 3 个 .ef0b4ddacc046d054f437ba0af966623 隐藏文件)
- /tvcustomer (除 lost+found 与 .ef0b4ddacc046d054f437ba0af966623 隐藏文件)
- /factory (除 lost+found, device.ini, media)
- 根目录可读文件: default.prop file_contexts seapp_contexts selinux_version sepolicy service_contexts ueventd.monaco.rc ueventd.rc property_contexts logo-ad
- /data/app 下 26 个已安装应用 APK

未能读取(需要 root):
- 块设备 /dev/block/mmcblk0p* (system:system 0660), 无法 dd 原始分区镜像
- /system/recovery.img, /system/bin/install-recovery.sh, /system/bin/netcfg, /system/bin/run-as, /system/bin/uncrypt, /system/etc/dhcpcd/dhcpcd-run-hooks
- /factory/device.ini, /factory/media
- /tvdatabase 与 /tvcustomer 下 3 个 .ef0b4ddacc046d054f437ba0af966623 文件及 lost+found
- /init.rc 等 init*.rc (root 0750), /sbin, /root, /cache
- /sdcard 及其他应用 /data/data 目录

校验: 见 x350_system_backup.tar.sha256
"""
    b64 = base64.b64encode(readme.encode("utf-8")).decode()
    cmd2 = ("busybox printf '%%s' '%s' | busybox base64 -d > %s/README.txt; "
            "busybox ls -la %s; busybox cat %s/README.txt" % (b64, USB_DIR, USB_DIR, USB_DIR))
    print(run(cmd2, wait=10))


PHASES = {
    "list": phase_list,
    "check": phase_check,
    "tar": phase_tar,
    "verify": phase_verify,
    "fetch": phase_fetch,
    "meta": phase_meta,
}

if __name__ == "__main__":
    for name in sys.argv[1:]:
        print("========== %s ==========" % name)
        PHASES[name]()
