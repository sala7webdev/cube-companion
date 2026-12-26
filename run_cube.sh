#!/bin/bash
# Starts Cube (kills an old copy first).
cd "$(dirname "$0")"
pkill -f cube_demo.py 2>/dev/null; sleep 0.5
GDK_BACKEND=x11 nohup python3 cube_demo.py >/dev/null 2>&1 &
echo "Cube started (pid $!)"
