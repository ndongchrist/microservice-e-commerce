#!/usr/bin/env bash
set -euo pipefail

# Copies every committed .env.example to a real .env (without overwriting an
# existing .env). Run once after cloning.
cd "$(dirname "$0")/.."

copy() {
  local example="$1"
  local target="${example%.example}"
  if [ -f "$target" ]; then
    echo "  skip   $target (already exists)"
  else
    cp "$example" "$target"
    echo "  create $target"
  fi
}

echo "Setting up .env files from .env.example templates:"
copy ".env.example"
for f in services/*/.env.example gateway/.env.example; do
  copy "$f"
done
echo "Done. Review the .env files before running 'make up'."
