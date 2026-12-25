import tv2345 as t

F = "/data/system/users/0/package-restrictions.xml"
PKGS = ["com.stv.bootadmanager", "com.stv.deskplatform", "com.stv.appdaemon", "com.letv.lekids", "com.stv.litemode", "com.stv.commonservice"]

for p in PKGS:
    out = t.run('busybox grep \'<pkg name="%s"\' %s' % (p, F), wait=20)
    print("%-26s -> %s" % (p, out.strip()[:160] or "(not found)"))
