# on the Duo: both screens every GAP seconds into /data/local/tmp/fpt/, named by the clock (ms) and the display, until fpt/stop is there or the test copy ends
D=/data/local/tmp/fpt; mkdir -p $D; rm -f $D/stop; GAP=${1:-3}
S=$(dumpsys SurfaceFlinger --display-id | awk '/^Display/ {n++; print $2 ":" (n == 1 ? "a" : "b")}')
while [ ! -e $D/stop ] && [ -n "$(pidof com.jack.fusiondual.playtest)" ]; do
  for s in $S; do t=$(date +%s%3N); screencap -d ${s%:*} -p $D/tmp.png && mv $D/tmp.png $D/$t.${s#*:}.png; done
  sleep $GAP
done
echo done > $D/ended