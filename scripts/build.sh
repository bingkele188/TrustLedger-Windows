#!/bin/zsh
set -e
cd -- "${0:A:h:h}"
exec python3 scripts/setup.py --build
