#!/usr/bin/env bash
# Exercise the installer entry point with and without a terminal.
set -Eeuo pipefail
installer=$(realpath "$(dirname "$0")/../install/codex-ai-server.sh")
test_dir=$(mktemp -d)
trap 'rm -rf "$test_dir"' EXIT
export test_dir installer
export PATH="$test_dir:$PATH"
cat > "$test_dir/mktemp" <<'MOCK'
#!/bin/bash
if [[ $1 == /tmp/codexai-installer-* ]]; then
    exec /usr/bin/mktemp "$test_dir/installer-log.XXXXXX"
fi
exec /usr/bin/mktemp "$@"
MOCK
cat > "$test_dir/pct" <<'MOCK'
#!/bin/bash
case "$1" in
    list) echo '201 running codex-ai-server' ;;
    status) echo 'status: running' ;;
    config) echo 'unprivileged: 1' ;;
    exec)
        case "$4" in
            bash)
                cat >/dev/null
                echo 'setup progress' >&2
                [[ ${simulate_failure:-0} == 0 ]] || exit 1
                echo 'http://192.0.2.1:3210' ;;
            /opt/codex-ai/lazyfish/lazyfish) echo 'dummy-test-token' ;;
        esac ;;
esac
MOCK
chmod +x "$test_dir"/{pct,mktemp}

script -qefc 'bash "$installer" --lazyfish-only' /dev/null </dev/null | tr -d '\r' > "$test_dir/terminal"
expected=$(printf '%s\n' 'Weboberfläche: http://192.0.2.1:3210' 'Web-Token: dummy-test-token')
[[ $(tail -n2 "$test_dir/terminal") == "$expected" ]]
grep -F 'erfolgreich mit Token-Anmeldung installiert' "$test_dir/terminal" >/dev/null

bash "$installer" --lazyfish-only > "$test_dir/redirected"
grep -Fx 'Web-Token abrufen: pct exec 201 -- /opt/codex-ai/lazyfish/lazyfish token' "$test_dir/redirected" >/dev/null
if grep -F 'dummy-test-token' "$test_dir/redirected" "$test_dir"/installer-log.*; then exit 1; fi

if simulate_failure=1 bash "$installer" --lazyfish-only > "$test_dir/failed"; then exit 1; fi
if grep -F 'erfolgreich mit Token-Anmeldung installiert' "$test_dir/failed"; then exit 1; fi
printf 'OK: Terminal, umgeleitete Ausgabe, Logdateien und Fehlerfall geprüft.\n'
