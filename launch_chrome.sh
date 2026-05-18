#!/bin/bash
# Launch Chrome with remote debugging so Playwright can connect.
# Your existing profile/cookies/login stay in /tmp/chrome-debug.
# If you want to use your real profile instead, replace the --user-data-dir path.

google-chrome \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.chrome-fb-session" \
  --no-first-run \
  --no-default-browser-check \
  "https://www.facebook.com/groups/bestbdgroup"
