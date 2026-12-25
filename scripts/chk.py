import sys
import tv2345 as t

CMDS = [
    ('time', 'date +%T'),
    ('aerial_alive', 'ps | busybox grep -c orchard'),
    ('disabled', 'busybox grep -o "enabled=\\"2\\"[^>]*" /data/system/users/0/package-restrictions.xml'),
    ('lastkill', 'busybox grep "force stop app.orchard" /data/Logs/Log.0/logcat.log | busybox tail -1'),
    ('fastplay', 'busybox ls /fastplay/'),
]

for name, c in CMDS:
    if len(sys.argv) > 1 and name not in sys.argv[1:]:
        continue
    out = t.run(c, wait=30)
    print('### %s' % name)
    print(out[:1200])
