import tv2345 as t

F = "/data/local/tmp/pr3.xml"
DEST = "/data/system/users/0/package-restrictions.xml"

cmds = [
    # 1) set="3" -> set="5" on the HOME preference item
    r'''busybox sed -i 's/set="3">/set="5">/' ''' + F,
    # 2) insert two extra <set> candidates before the lekids entry
    r'''busybox sed -i 's#<set name="com.letv.lekids#<set name="com.stv.appdaemon/.ui.DaemonActivity" />\n<set name="com.stv.deskplatform/.ui.activity.ExternalJumpActivity" />\n<set name="com.letv.lekids#' ''' + F,
    "busybox ls -l " + F,
    r'''busybox grep -m1 -A7 'match="100000"' ''' + F,
]

for c in cmds:
    print("$", c[:90])
    print(t.run(c, wait=25)[:800])
    print()
