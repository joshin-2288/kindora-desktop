#!/bin/zsh
# Double-click this file in Finder to open Kindora in your browser.
#
# macOS puts a "quarantine" flag on everything that arrives in a download, and
# Gatekeeper then says it cannot verify the file is free of malware, which is
# easy to read as a virus warning. This file is a launcher, not an app: it runs
# the project's own Python. The tag is cleared below so the rest of the project
# stops asking. If macOS refuses THIS file before it can run, right-click it,
# choose Open once, then Open again in the dialog. After that it is remembered.

cd "$(dirname "$0")" || exit 1

# Downloading a folder of scripts, fonts and data tags every file inside it.
# Clearing the tag here is what keeps the "unidentified developer" warning from
# coming back for the app's own files.
xattr -dr com.apple.quarantine . 2>/dev/null

if [ -x .venv/bin/python ]; then
  ./.venv/bin/python run_app.py
else
  # No project environment yet. run_app.py prints how to make one, and the
  # Mac's built-in python3 can still be used when it already has Streamlit.
  python3 run_app.py
fi

# Keep the Terminal window open if something went wrong, so the message stays
# readable instead of vanishing.
if [ $? -ne 0 ]; then
  echo
  read -r "?Press Return to close this window."
fi
