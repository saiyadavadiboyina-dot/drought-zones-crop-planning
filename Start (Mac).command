#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! /bin/bash tools/mac.sh start; then
  echo
  read -r -p "Press Enter to close this window. "
fi
