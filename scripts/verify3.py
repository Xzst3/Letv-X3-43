import tv2345 as t

CMDS = [
    ('wc', 'busybox wc -l /data/local/backup/pr.xml.bak /data/local/tmp/pr3.xml'),
    ('pkgs', 'busybox grep -c "<pkg " /data/local/tmp/pr3.xml'),
    ('pkgs_bak', 'busybox grep -c "<pkg " /data/local/backup/pr.xml.bak'),
    ('bad_enabled', 'busybox grep -c "enabled=." /data/local/tmp/pr3.xml'),
    ('en0', 'busybox grep -c \'enabled="0"\' /data/local/tmp/pr3.xml'),
    ('en2', 'busybox grep -c \'enabled="2"\' /data/local/tmp/pr3.xml'),
    ('home_item', 'busybox grep -c \'match="100000" set="5"\' /data/local/tmp/pr3.xml'),
    ('set_lines', 'busybox grep -c "<set name=" /data/local/tmp/pr3.xml'),
    ('set_lines_bak', 'busybox grep -c "<set name=" /data/local/backup/pr.xml.bak'),
    ('tail', 'busybox tail -2 /data/local/tmp/pr3.xml'),
]
for name, c in CMDS:
    print(name, '=>', repr(t.run(c, wait=25))[:400])
