#!/bin/bash
set -eu
exec python3 -I "$(dirname "$0")/scan.py"
