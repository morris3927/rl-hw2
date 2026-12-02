#!/usr/bin/env bash
set -e
source "$(dirname "${BASH_SOURCE[0]}")/native_runtime.sh"
exec python "$@"
