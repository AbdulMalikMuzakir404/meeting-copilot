#!/bin/sh
# Builds the macOS capture helper (system audio + global hold keys) into native/macos/bin/syscap.
set -e
cd "$(dirname "$0")/../native/macos"
mkdir -p bin
swiftc -O syscap.swift -o bin/syscap
echo "built native/macos/bin/syscap"
