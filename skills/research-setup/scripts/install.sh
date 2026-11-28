#!/usr/bin/env bash
# Shim: runs the plugin's installer (three folders up from this file).
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)/install.sh" "$@"
