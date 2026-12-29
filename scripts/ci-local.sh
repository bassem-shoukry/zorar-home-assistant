#!/usr/bin/env bash
# Runs hassfest, the Home Assistant validator that GitHub runs here, on this machine against one commit.
# Run it before every push; the pre-push hook runs it too: git config core.hooksPath scripts/hooks
#
#   scripts/ci-local.sh [ref]   # HEAD without a ref
#
# Needs uv. The first run of a day downloads hassfest from Home Assistant's dev branch, the version that
# GitHub's action uses, into ~/.cache/zorar-hassfest. The HACS check reads the repository on GitHub, so it
# runs only there.
set -euo pipefail

root=$(git rev-parse --show-toplevel)
sha=$(git -C "$root" rev-parse --verify "${1:-HEAD}^{commit}")
cache=${XDG_CACHE_HOME:-$HOME/.cache}/zorar-hassfest
core="$cache/core"
command -v uv > /dev/null || { echo "ci-local: uv is missing, see https://docs.astral.sh/uv/" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT TERM

refresh=
if [ -z "$(find "$cache/ready" -mtime -1 2> /dev/null)" ]; then
    refresh=1
    mkdir -p "$cache" "$work/core"
    if ! curl -fsSL --retry 5 --retry-all-errors -o "$work/core.tgz" \
        https://codeload.github.com/home-assistant/core/tar.gz/refs/heads/dev; then
        [ -f "$cache/ready" ] || { echo "ci-local: could not download hassfest." >&2; exit 1; }
        echo "ci-local: WARNING: could not download today's hassfest, using the last one." >&2
        refresh=
    fi
fi

if [ -n "$refresh" ]; then
    # Home Assistant's own tests are most of the download, and hassfest does not need them.
    tar -xzf "$work/core.tgz" -C "$work/core" --strip-components=1 --exclude '*/tests/*'
    rm -rf "$core" "$cache/ready"
    mv "$work/core" "$core"
    cd "$core"
    pin() { sed -n "s/^\($1==[^ ;]*\).*/\1/p" "$2" | head -n 1; }
    # The newest uv, from PyPI: an older one does not know the Python release that hassfest needs.
    new_uv() { uv tool run --quiet uv@latest "$@"; }
    # Exactly the release Home Assistant names: its pinned packages do not install on a newer Python.
    python=$(cat .python-version)
    # The packages of hassfest's own Docker image (script/hassfest/docker/Dockerfile).
    new_uv venv --quiet --clear --python "$python" "$cache/venv"
    export VIRTUAL_ENV="$cache/venv"
    new_uv pip install --quiet "$(pin pipdeptree requirements_test.txt)" "$(pin tqdm requirements_test.txt)" \
        "$(pin ruff requirements_test_pre_commit.txt)"
    new_uv pip install --quiet -c homeassistant/package_constraints.txt -r requirements.txt
    new_uv pip install --quiet --no-deps -e packages/hassfest
    touch "$cache/ready"
fi

mkdir "$work/commit"
git -C "$root" archive "$sha" | tar -x -C "$work/commit"
cd "$core"
"$cache/venv/bin/python" -m script.hassfest --action validate \
    --integration-path "$work/commit/custom_components/zorar"
echo "ci-local: $sha passed hassfest."
