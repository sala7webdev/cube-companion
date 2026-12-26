#!/bin/bash
# Starts Cube (kills an old copy first). Reminders sped up 5x only while this is a demo.
cd "$(dirname "$0")"
pkill -f cube_demo.py 2>/dev/null; sleep 0.5
GDK_BACKEND=x11 nohup python3 cube_demo.py --fast 5 >/dev/null 2>&1 &
echo "Cube started (pid $!)"
