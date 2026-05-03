#!/usr/bin/env bash
# macOS double-click launcher — Finder treats .command as runnable.
# After the first launch, run: xattr -d com.apple.quarantine start.command
# (only needed on the first download to bypass macOS quarantine.)
exec "$(dirname "$0")/start.sh"
