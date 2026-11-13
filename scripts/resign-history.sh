#!/usr/bin/env bash
# Re-sign the history of main and develop with YOUR signing key (run on your own machine).
# Each commit is rebuilt from its exact original snapshot (tree), message, author, author date
# and committer date; only the signature is new. Nothing in the code changes. A commit whose
# committer was someone else (the initial commit by Claude) keeps its author and gets you as
# committer, so GitHub can verify it.
#
# Usage:  bash resign-history.sh          # dry run: builds the new history locally, pushes nothing
#         bash resign-history.sh --push   # also force-pushes main + develop and re-signs the tag
set -euo pipefail
MODE="${1:-}"

ME_NAME="$(git config user.name)"
ME_EMAIL="$(git config user.email)"
TAG=v0.1.0-beta.1

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Commit or stash your changes first."
  exit 1
fi

git fetch origin --tags --force
OLD_MAIN=$(git rev-parse origin/main)
OLD_DEV=$(git rev-parse origin/develop)
TAG_TARGET=$(git rev-parse "$TAG^{commit}" 2>/dev/null || true)

declare -A NEW
total=$(git rev-list --count origin/main origin/develop)
n=0
for c in $(git rev-list --reverse --topo-order origin/main origin/develop); do
  n=$((n + 1))
  parents=()
  for p in $(git show -s --format=%P "$c"); do
    parents+=(-p "${NEW[$p]}")
  done
  cname=$(git show -s --format=%cn "$c")
  cemail=$(git show -s --format=%ce "$c")
  if [ "$cemail" != "$ME_EMAIL" ]; then
    cname=$ME_NAME
    cemail=$ME_EMAIL
  fi
  NEW[$c]=$(git cat-file commit "$c" | sed '1,/^$/d' |
    GIT_AUTHOR_NAME="$(git show -s --format=%an "$c")" \
    GIT_AUTHOR_EMAIL="$(git show -s --format=%ae "$c")" \
    GIT_AUTHOR_DATE="$(git show -s --format=%ad --date=raw "$c")" \
    GIT_COMMITTER_NAME="$cname" \
    GIT_COMMITTER_EMAIL="$cemail" \
    GIT_COMMITTER_DATE="$(git show -s --format=%cd --date=raw "$c")" \
    git commit-tree -S "$(git rev-parse "$c^{tree}")" "${parents[@]}")
  printf '\rre-signed %d/%d' "$n" "$total"
done
echo

NEW_MAIN=${NEW[$OLD_MAIN]}
NEW_DEV=${NEW[$OLD_DEV]}

# Safety checks: identical snapshots, messages and dates; every commit signed.
[ "$(git rev-parse "$NEW_MAIN^{tree}")" = "$(git rev-parse "$OLD_MAIN^{tree}")" ] || { echo "STOP: main snapshot differs"; exit 1; }
[ "$(git rev-parse "$NEW_DEV^{tree}")" = "$(git rev-parse "$OLD_DEV^{tree}")" ] || { echo "STOP: develop snapshot differs"; exit 1; }
for pair in "$OLD_MAIN $NEW_MAIN" "$OLD_DEV $NEW_DEV"; do
  set -- $pair
  diff <(git log --format='%ad|%cd|%an|%s' --date=raw "$1") \
       <(git log --format='%ad|%cd|%an|%s' --date=raw "$2") >/dev/null || { echo "STOP: dates/authors/messages differ"; exit 1; }
done
unsigned=$(git log --format='%G?' "$NEW_MAIN" "$NEW_DEV" | grep -c '^N$' || true)
[ "$unsigned" = 0 ] || { echo "STOP: $unsigned commits are not signed"; exit 1; }

git update-ref refs/heads/resigned-main "$NEW_MAIN"
git update-ref refs/heads/resigned-develop "$NEW_DEV"
echo "OK: $total commits re-signed; snapshots, messages, authors and dates identical."
echo "Inspect before pushing:  git log --show-signature -3 resigned-develop"

if [ "$MODE" = "--push" ]; then
  git push --force-with-lease=main:"$OLD_MAIN" --force-with-lease=develop:"$OLD_DEV" \
    origin "$NEW_MAIN":refs/heads/main "$NEW_DEV":refs/heads/develop
  if [ -n "$TAG_TARGET" ] && [ -n "${NEW[$TAG_TARGET]:-}" ]; then
    git tag -f -s "$TAG" "${NEW[$TAG_TARGET]}" -m "$(git tag -l --format='%(contents:subject)' "$TAG")"
    git push --force origin "refs/tags/$TAG"
  fi
  git checkout -q main && git reset -q --hard origin/main
  if git show-ref -q --verify refs/heads/develop; then
    git branch -q -f develop origin/develop
  fi
  git branch -q -D resigned-main resigned-develop
  echo "Pushed: main, develop and $TAG are re-signed."
fi
