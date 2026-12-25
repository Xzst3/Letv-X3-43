import sys
sys.path.insert(0, r"C:\Users\Asus\Documents\Qoder\2026-12-23\6937cece\rom")
import tv2345 as t
from ext4 import Ext4

# pull device app list in chunks
lines = []
start = 1
while start <= 69:
    out = t.run("busybox sed -n '%d,%dp' /data/local/tmp/devapps.txt" % (start, start + 30), wait=25)
    got = [x.strip() for x in out.splitlines() if x.strip() and x.strip().endswith(".apk")]
    if not got:
        break
    lines.extend(got)
    start += 30
print("device apps:", len(lines))

e = Ext4(r"C:\Users\Asus\Documents\Qoder\2026-12-23\6937cece\rom\slim_system.img")
ino = e.path("/app")
slim = sorted(n for n, i2, ft in e.listdir(ino) if n.endswith(".apk"))
dev = sorted(set(lines))
print("slim apps:", len(slim))

sd, ss = set(dev), set(slim)
print("\n=== only on DEVICE (removed in slim) ===")
for x in sorted(sd - ss):
    print("  ", x)
print("\n=== only in SLIM (added) ===")
for x in sorted(ss - sd):
    print("  ", x)
