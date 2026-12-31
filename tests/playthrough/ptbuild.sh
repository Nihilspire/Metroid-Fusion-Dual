#!/bin/bash
cd "$(dirname "$0")" && python3 -B ptbuild.py && nice -n 5 bash ~/fusion-play/pt/tools/build_apk.sh 2>&1 | tail -6
aapt dump badging ~/fusion-play/pt/out/*.apk | grep -E "^package|application-label:|debuggable"