#!/usr/bin/env bash
set -euo pipefail
if git diff --cached --quiet; then exit 0; fi
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git commit -m "$1"
for wait in 2 5 10; do
  git fetch origin main
  if git merge-base --is-ancestor HEAD origin/main; then exit 0; fi
  git diff --quiet HEAD^ origin/main -- site/2027.json site/sources.json production.json '*.py' analysis/reviewed-inputs.json || {
    echo "::error::Inputs changed during run. Retry against latest main."
    exit 1
  }
  git rebase origin/main
  git push origin HEAD:main && exit 0
  sleep "$wait"
done
exit 1
