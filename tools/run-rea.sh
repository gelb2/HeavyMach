#!/bin/sh
# REA를 실행한다. 저장소 루트의 .env.rea(Git 제외)에 PATH, JAVA_HOME, GHIDRA_INSTALL_DIR을 적는다.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ -f "$root/.env.rea" ]; then
  set -a
  . "$root/.env.rea"
  set +a
fi
exec rea "$@"
