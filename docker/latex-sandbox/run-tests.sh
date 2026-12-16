#!/usr/bin/env bash
# Builds the sandbox and runs it hardened on an internal Docker network, then:
#   1. runs pytest from a second container on that network,
#   2. checks the sandbox can't reach the internet,
#   3. checks no escape or \write18 files were left anywhere in the container.
# Hardening flags match the latex-sandbox service in docker/compose.yml. Keep them in sync.
set -euo pipefail
cd "$(dirname "$0")"

NAME=hiremotion-latex-sandbox-test
NET=$NAME-net
VOL=$NAME-work
# Small limits so the limit tests run quickly.
LIMITS=(
  -e SANDBOX_TIMEOUT_SECONDS=8
  -e SANDBOX_CPU_SECONDS=6
  -e SANDBOX_MAX_REQUEST_MB=2
  -e SANDBOX_OUTPUT_MB=2
  -e SANDBOX_MAX_FILES=20
)

cleanup() {
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
  docker volume rm "$VOL" >/dev/null 2>&1 || true
}
trap cleanup EXIT
cleanup

docker build -t hiremotion-latex-sandbox .
docker build --target test -t hiremotion-latex-sandbox-tests .

docker network create --internal "$NET" >/dev/null
docker volume create "$VOL" >/dev/null

# The job directory is a volume rather than tmpfs here, so the tests can inspect it.
docker run -d --name "$NAME" --network "$NET" \
  --read-only --tmpfs /tmp:size=16m \
  -v "$VOL:/jail/work" \
  --cap-drop ALL --cap-add CHOWN --cap-add SETUID --cap-add SETGID --cap-add SYS_CHROOT \
  --security-opt no-new-privileges --pids-limit 128 --memory 1536m --cpus 2 \
  -e SANDBOX_KEEP_WORKDIRS=1 "${LIMITS[@]}" \
  hiremotion-latex-sandbox >/dev/null

for _ in $(seq 60); do
  status=$(docker inspect -f '{{.State.Health.Status}}' "$NAME")
  [ "$status" = healthy ] && break
  sleep 1
done
if [ "$status" != healthy ]; then
  docker logs "$NAME"
  echo "sandbox did not become healthy" >&2
  exit 1
fi

echo "== pytest"
docker run --rm --network "$NET" \
  -v "$VOL:/sandbox-work:ro" \
  -e SANDBOX_URL="http://$NAME:8080" -e SANDBOX_WORKDIR=/sandbox-work "${LIMITS[@]}" \
  hiremotion-latex-sandbox-tests pytest "$@"

echo "== egress"
# Exits 0 only if it could resolve a name or open a connection to the internet.
probe='
import socket, sys
try:
    socket.getaddrinfo("example.com", 443)
    sys.exit(0)
except OSError:
    pass
try:
    socket.create_connection(("1.1.1.1", 443), timeout=5).close()
    sys.exit(0)
except OSError:
    sys.exit(1)
'
if docker exec "$NAME" python -c "$probe"; then
  echo "FAIL: the sandbox reached the internet" >&2
  exit 1
fi
# Control: the same probe from a container with normal networking, to prove the probe works.
if docker run --rm hiremotion-latex-sandbox python -c "$probe"; then
  echo "ok: no egress from the sandbox (control container did reach the internet)"
elif [ -n "${CI:-}" ]; then
  echo "FAIL: the egress control could not reach the internet, so the check proves nothing" >&2
  exit 1
else
  echo "warning: no internet on this machine, so the egress check proves nothing" >&2
fi

echo "== leftover files"
# Privileged exec for this inspection only: the container's own processes can't read every
# directory, and the scan must not skip any.
leftovers=$(docker exec --privileged "$NAME" find / \( -path /proc -o -path /sys \) -prune \
  -o \( -name 'escape-*' -o -name 'w18-*' \) -print)
if [ -n "$leftovers" ]; then
  echo "FAIL: files written outside the job directories:" >&2
  echo "$leftovers" >&2
  exit 1
fi
echo "ok: no escape or \\write18 files in the container"
