#!/usr/bin/env bash
#
# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT
#

set -euo pipefail

REPOSITORY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly REPOSITORY_ROOT
readonly TOOLS_DIRECTORY="$REPOSITORY_ROOT/.build/fhir-tools"
# Overridable so concurrent builds can each own a cloned cache; two Publishers writing one cache
# corrupt it. Defaults to the shared warm cache for an ordinary single-guide build.
readonly FHIR_TOOL_HOME="${GROVE_FHIR_HOME_OVERRIDE:-$REPOSITORY_ROOT/.build/fhir-home}"
readonly FHIR_PACKAGE_CACHE="$FHIR_TOOL_HOME/.fhir/packages"
JAVA_COMMAND="java"
if [[ -x "$REPOSITORY_ROOT/.build/jdk21/Contents/Home/bin/java" ]]; then
  JAVA_COMMAND="$REPOSITORY_ROOT/.build/jdk21/Contents/Home/bin/java"
fi
readonly JAVA_COMMAND
readonly JAVA_MEMORY_ARGUMENTS=("-Xmx4g" "-XX:MaxMetaspaceSize=512m")
# A build that owns its home (Scripts/build-guides-parallel.sh) gets its own temporary directory as
# well. The Publisher writes its log and scratch files under java.io.tmpdir, which is otherwise the
# /tmp that every concurrent build shares.
java_temporary_arguments=()
if [[ -n "${GROVE_FHIR_HOME_OVERRIDE:-}" ]]; then
  mkdir -p "$FHIR_TOOL_HOME/tmp"
  java_temporary_arguments=("-Djava.io.tmpdir=$FHIR_TOOL_HOME/tmp")
fi
readonly java_temporary_arguments

cd "$REPOSITORY_ROOT"
export PATH="$REPOSITORY_ROOT/node_modules/.bin:$PATH"
# Scripts/build-guides-parallel.sh bootstraps once with --bootstrap-only, then runs its concurrent
# builds with GROVE_SKIP_BOOTSTRAP=1: concurrent bootstraps would race on the Bundler
# configuration, the binstubs, and the tool archives they all share.
bootstrap_only=false
if [[ "${1:-}" == "--bootstrap-only" ]]; then
  bootstrap_only=true
  shift
fi
readonly bootstrap_only
case "${GROVE_SKIP_BOOTSTRAP:-0}" in
  0|"") skip_bootstrap=false ;;
  1) skip_bootstrap=true ;;
  *) echo "GROVE_SKIP_BOOTSTRAP must be 0 or 1" >&2; exit 2 ;;
esac
readonly skip_bootstrap
case "${GROVE_TX_OFFLINE:-0}" in
  0|"") offline_build=false ;;
  1) offline_build=true ;;
  *) echo "GROVE_TX_OFFLINE must be 0 or 1" >&2; exit 2 ;;
esac
readonly offline_build

# The online lane depends on a public terminology server that is sometimes briefly unreachable, failing a build
# that would otherwise pass. Wait for it to answer before each guide, and fail with a clear message if it stays down.
wait_for_terminology_server() {
  local server="${GROVE_TX_SERVER:-https://tx.fhir.org}"
  local attempt
  for attempt in 1 2 3 4 5; do
    if curl --silent --fail --max-time 30 --output /dev/null "$server/r4/metadata"; then
      return 0
    fi
    echo "Terminology server $server did not answer (attempt $attempt of 5); retrying in $((attempt * 30)) seconds" >&2
    sleep $((attempt * 30))
  done
  echo "error: terminology server $server did not answer; rerun the build once it is reachable" >&2
  return 1
}

check_guide_qa() {
  if [[ "$offline_build" == "true" ]]; then
    python3 "$REPOSITORY_ROOT/Scripts/check-guide-qa.py" \
      --offline-terminology "$@"
  else
    python3 "$REPOSITORY_ROOT/Scripts/check-guide-qa.py" "$@"
  fi
}

if [[ "$offline_build" == "true" ]]; then
  if [[ -n "${GROVE_TX_SERVER:-}" ]]; then
    echo "GROVE_TX_SERVER is prohibited when GROVE_TX_OFFLINE=1" >&2
    exit 2
  fi
  export BUNDLE_FROZEN=true
fi
if [[ "$skip_bootstrap" == "false" ]]; then
  bundle config set --local path "$REPOSITORY_ROOT/.build/bundle"
  bundle config set --local bin "$REPOSITORY_ROOT/.build/bin"
  if [[ "$offline_build" == "true" ]]; then
    # Release builds bootstrap these dependencies in an explicit online phase. Re-resolve the
    # complete bundle locally here so a missing gem fails instead of falling back to RubyGems.
    bundle install --local --jobs 4
    bundle check
  else
    bundle install --jobs 4 --retry 3
  fi
  bundle binstubs jekyll
  if [[ "$offline_build" == "true" ]]; then
    # This re-hashes Publisher, Validator, the template, and the external FHIR package closure,
    # then seeds the isolated package cache exclusively from those verified local archives.
    ./Scripts/download-fhir-tools.sh --offline "$TOOLS_DIRECTORY"
  else
    ./Scripts/download-fhir-tools.sh "$TOOLS_DIRECTORY"
  fi
fi
export PATH="$REPOSITORY_ROOT/.build/bin:$PATH"
if [[ "$bootstrap_only" == "true" ]]; then
  exit 0
fi

if [[ "$#" -eq 0 ]]; then
  guides=()
  while IFS= read -r guide; do
    guides+=("$guide")
  done < <(python3 -c 'import json; print("\n".join(guide["source"] for guide in json.load(open("publication/config.json", encoding="utf-8"))["guides"]))')
else
  guides=("$@")
fi

clean_generated_guide_content() {
  local guide="$1"
  local directory
  for directory in fsh-generated output temp template translations; do
    local generated="$REPOSITORY_ROOT/$guide/$directory"
    if [[ -d "$generated" ]]; then
      find "$generated" -depth -delete
    fi
  done
}

for guide in "${guides[@]}"; do
  test -f "$guide/sushi-config.yaml"
  echo "Building $guide"
  clean_generated_guide_content "$guide"
  # The Publisher writes the combined package before Jekyll creates output/, so the clean
  # above leaves it nowhere to write and the package is silently never produced.
  mkdir -p "$REPOSITORY_ROOT/$guide/output"
  # The Publisher validates codings against a terminology server. The server's cache lives in
  # each guide's input-cache, which is never committed: it holds thousands of SNOMED and LOINC
  # concepts this project has no licence to redistribute, and it is not ours to relicense under
  # the repository's MIT terms.
  #
  # GROVE_TX_OFFLINE=1 builds without a server. That cannot validate every external coding, so it
  # is the structural/package lane only; an approved online terminology attestation is separate.
  if [[ "$offline_build" == "true" ]]; then
    publisher_arguments=(-ig ig.ini -tx n/a -no-network)
  else
    wait_for_terminology_server
    publisher_arguments=(-ig ig.ini -tx "${GROVE_TX_SERVER:-https://tx.fhir.org}")
  fi
  guide_package_directory="$REPOSITORY_ROOT/.build/guide-packages/$guide"
  if [[ -d "$guide_package_directory" ]]; then
    find "$guide_package_directory" -depth -delete
  fi
  mkdir -p "$guide_package_directory"
  has_local_guide_packages=false
  # The dependencies, and the version each one is pinned at, come from the guide's own
  # sushi-config.yaml. A name or a version written here as well would be a second place to
  # forget: the staged file has to carry the pinned version, or the Publisher ignores it and
  # falls back to the network, where these packages are not published.
  while read -r dependency version; do
    [[ -z "$dependency" ]] && continue
    test -f "$REPOSITORY_ROOT/$dependency/output/package.tgz"
    node "$REPOSITORY_ROOT/Scripts/cache-fhir-package.cjs" \
      --cache-root "$FHIR_PACKAGE_CACHE" \
      "$REPOSITORY_ROOT/$dependency/output/package.tgz"
    cp "$REPOSITORY_ROOT/$dependency/output/package.tgz" \
      "$guide_package_directory/org.grovealliance.fhir.$dependency-$version.tgz"
    has_local_guide_packages=true
  done < <(python3 "$REPOSITORY_ROOT/Scripts/guide-build-plan.py" --dependencies "$guide")
  if [[ "$has_local_guide_packages" == "true" ]]; then
    publisher_arguments+=(
      -packages
      "$guide_package_directory"
    )
  fi
  if [[ "$offline_build" == "true" && "${GROVE_CAPTURE_GUIDE_INPUTS:-0}" == "1" ]]; then
    python3 "$REPOSITORY_ROOT/Scripts/guide_package_inputs.py" \
      --cache "$FHIR_PACKAGE_CACHE" --guide "$guide" --before
  fi
  (
    cd "$guide"
    GROVE_FHIR_TOOL_HOME="$FHIR_TOOL_HOME" \
    NODE_OPTIONS="--require=$REPOSITORY_ROOT/Scripts/sushi-cache-home.cjs" \
      "$JAVA_COMMAND" "${JAVA_MEMORY_ARGUMENTS[@]}" \
      ${java_temporary_arguments[@]+"${java_temporary_arguments[@]}"} -Djava.awt.headless=true \
      -Duser.home="$FHIR_TOOL_HOME" -jar "$TOOLS_DIRECTORY/publisher.jar" \
      "${publisher_arguments[@]}"
  ) || {
    # Publisher can report a transient combined-package write failure before Jekyll
    # creates output/, or Publisher 2.3.3 can return nonzero when its absent offline
    # terminology client cannot validate a registered MIME code. Accept only a fully
    # materialized package whose fail-closed QA ledger passes the same audit used
    # below; --offline-terminology recognizes only that exact registry-backed defect.
    test -f "$REPOSITORY_ROOT/$guide/output/package.tgz"
    test -f "$REPOSITORY_ROOT/$guide/output/qa.json"
    check_guide_qa "$REPOSITORY_ROOT/$guide"
  }
  # The exact SUSHI index is ignored and remains only on the runner that built
  # this guide. Verify it here so local, draft, release, and deployment builds
  # all enforce the same reviewed artifact surface before output can be reused.
  python3 "$REPOSITORY_ROOT/Scripts/render-artifact-allowlist.py" \
    --check-generated "$guide"
  if [[ "$guide" == "mobile" ]]; then
    python3 "$REPOSITORY_ROOT/Scripts/check-semantic-baseline.py"
  fi
done

check_guide_qa "${guides[@]}"
