#!/bin/sh
# Runs inside the sandbox. Only .next and /tmp are writable.
set -eu
node_modules/.bin/next typegen
node_modules/.bin/tsc --noEmit --incremental false
node_modules/.bin/next build
