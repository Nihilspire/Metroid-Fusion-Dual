# duo.ps1 install|feed|start|pull|stop -Id SERIAL -Dir FOLDER [-From piece] [-Gap 3]: the test copy (ptbuild.sh) on a two-screen device. FOLDER, outside this source, holds
# playtest.apk, play.tape (join.py) and rom.gba, and gets play.log and shots\ (game art: it stays on this PC). The app's own package and saves aren't touched.
param([string]$Do, [string]$Id, [string]$Dir, [int]$From = -1, [int]$Gap = 3, [string]$Adb = 'adb')
$p = 'com.jack.fusiondual.playtest'; $t = '/data/local/tmp'
switch ($Do) {
  'install' { & $Adb -s $Id install -r "$Dir\playtest.apk" }
  'feed' { foreach ($f in 'play.tape', 'rom.gba') { & $Adb -s $Id push "$Dir\$f" "$t/fpt_$f" }; & $Adb -s $Id push "$PSScriptRoot\settings.xml" "$t/fpt_prefs.xml"; & $Adb -s $Id push "$PSScriptRoot\shots.sh" "$t/fpt_shots.sh"
    & $Adb -s $Id shell "run-as $p sh -c 'mkdir -p files shared_prefs; cat $t/fpt_play.tape > files/play.tape; cat $t/fpt_rom.gba > files/rom.gba; cat $t/fpt_prefs.xml > shared_prefs/fusiondual.xml; md5sum files/rom.gba files/play.tape'; rm $t/fpt_play.tape $t/fpt_rom.gba $t/fpt_prefs.xml" }
  'start' { & $Adb -s $Id shell "touch $t/fpt/stop; am force-stop $p"
    if ($From -ge 0) { & $Adb -s $Id shell "run-as $p sh -c 'echo $From > files/play.from'" } else { & $Adb -s $Id shell "run-as $p sh -c 'rm -rf files/play.from files/play.log files/usa/* files/play*.st'; rm -rf $t/fpt" }
    & $Adb -s $Id shell "am start -n $p/com.jack.fusiondual.MainActivity; sleep 3; nohup sh $t/fpt_shots.sh $Gap > /dev/null 2>&1 &" }
  'pull' { New-Item -ItemType Directory -Force "$Dir\shots" | Out-Null; cmd /c "$Adb -s $Id exec-out run-as $p cat files/play.log > ""$Dir\play.log"""
    $have = @{}; Get-ChildItem "$Dir\shots" -Filter *.png | ForEach-Object { $have[$_.Name] = 1 }
    $new = @(& $Adb -s $Id shell "ls $t/fpt" | ForEach-Object { $_.Trim() } | Where-Object { $_ -match '^\d+\.[ab]\.png$' -and -not $have[$_] })
    if ($new.Count -gt 1) { $new = $new[0..($new.Count - 2)]; [IO.File]::WriteAllText("$Dir\list.txt", ($new -join "`n") + "`n"); & $Adb -s $Id push "$Dir\list.txt" "$t/fpt_list.txt" | Out-Null
      cmd /c "$Adb -s $Id exec-out ""cd $t/fpt && tar -cf - -T $t/fpt_list.txt"" > ""$Dir\new.tar"""; tar -xf "$Dir\new.tar" -C "$Dir\shots"; Remove-Item "$Dir\new.tar" }
    "$($new.Count) new"; Get-Content "$Dir\play.log" -Tail 1 }
  'stop' { & $Adb -s $Id shell "touch $t/fpt/stop; am force-stop $p" }
}
