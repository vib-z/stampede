#!/bin/sh
# A Gemini CLI hook of the stampede-status extension: it prints the Program Status (OSC 7501) state $1 to the terminal
# Gemini runs in, then the empty answer Gemini reads from a hook. Gemini prints no status of its own.
cat >/dev/null
{ printf '\033]7501;state=%s:app=gemini\033\\' "$1" >/dev/tty; } 2>/dev/null
echo '{}'
