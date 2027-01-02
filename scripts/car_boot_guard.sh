#!/system/bin/sh
BB=/system/xbin/busybox
LOG=/data/local/g.log
umask 022
echo "start $(cat /proc/uptime)" >> $LOG
i=0
seen=0
while [ $i -lt 90 ]; do
  up=$($BB cut -d. -f1 /proc/uptime)
  bc=$(/system/bin/getprop sys.boot_completed)
  top=$(/system/bin/dumpsys activity activities 2>/dev/null | $BB grep 'mResumedActivity:' | $BB head -n 1)
  case "$top" in
    *io.github.ybshayu.ns*) seen=1;;
    *android.car.app.bt*|*android.car.app.radio*|*android.car.app.video*|*android.car.app.media*|*android.car.app.gps*|*com.autonavi.amapauto*)
      echo "guard up=$up top=$top" >> $LOG
      /system/bin/am start --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME -f 0x10000000 >> $LOG 2>&1
      $BB sleep 1
      /system/bin/am broadcast --user 0 -a android.car.action.ENTER_EMPTY_SOURCE >> $LOG 2>&1
      $BB sleep 2;;
  esac
  if [ "$bc" = "1" ] && [ "$seen" = "1" ] && [ "$up" -ge 50 ]; then
    echo "done up=$up" >> $LOG
    break
  fi
  if [ "$up" -ge 75 ]; then echo "timeout up=$up bc=$bc top=$top" >> $LOG; break; fi
  $BB sleep 1
  i=$((i+1))
done
chmod 0644 $LOG 2>/dev/null
