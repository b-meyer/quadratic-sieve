#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
mkdir -p bin
go build -trimpath -ldflags="-s -w" -o bin/qsp-cli .
