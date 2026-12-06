#!/usr/bin/env bash
set -euo pipefail
mission=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname -- "$mission")
engine="$root/.engine"
rev=d32a77a6331d7dc3ac780cf005855b4f3b7efbbe
tree="$engine/mission-007-${1:-upstream}"
if [[ ! -x "$engine/go/bin/go" ]]; then "$root/scripts/setup.sh"; fi
if [[ ! -e "$tree/.git" ]]; then
    git -C "$engine/forever" cat-file -e "$rev" || git -C "$engine/forever" fetch origin "$rev"
    git -C "$engine/forever" worktree add --detach "$tree" "$rev"
fi
cd "$tree"
[[ $(git rev-parse HEAD) == "$rev" ]]
case "${1:-upstream}" in
    upstream) [[ -z $(git status --porcelain) ]] ;;
    isolation)
      if git apply --check "$mission/isolation.patch"; then git apply "$mission/isolation.patch"; fi
      git apply --reverse --check "$mission/isolation.patch"
      git diff --binary | cmp "$mission/isolation.patch" -
      ;;
    *) exit 2 ;;
esac
export PATH="$engine/go/bin:$engine/protoc/bin:$engine/bin:$PATH"
export GOBIN="$engine/bin" GOCACHE="$engine/cache" GOMODCACHE="$engine/modules" GOPATH="$engine/gopath" GOTOOLCHAIN=local
make sim/core/proto/api.pb.go
CGO_ENABLED=0 GOAMD64=v2 go build -mod=readonly -p 2 -tags=with_db -ldflags "-s -w -X main.Version=mission-007-${1:-upstream}-$rev" -o "$engine/bin/wowsimcli-m007-${1:-upstream}" ./cmd/wowsimcli
