#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset AWS_PROFILE AWS_DEFAULT_PROFILE AWS_SESSION_TOKEN
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1 AWS_REGION=us-east-1 AWS_EC2_METADATA_DISABLED=true
export AWS_ENDPOINT_URL=http://127.0.0.1:14566 AWS_ENDPOINT_URL_S3=http://s3.localhost.localstack.cloud:14566
emulator=dataplatform-marketing-lab
case "${1:-}" in
  deploy)
    if [[ $(docker inspect --format '{{.State.Running}}' "$emulator" 2>/dev/null || true) != true ]]; then
      MSYS_NO_PATHCONV=1 docker run --rm -d --name "$emulator" -p 127.0.0.1:14566:4566 \
        -e FLOCI_DOCKER_RESOURCE_NAMESPACE="$emulator" -e FLOCI_SERVICES_ECR_KEEP_RUNNING_ON_SHUTDOWN=false \
        -v /var/run/docker.sock:/var/run/docker.sock floci/floci:2.7.0
    fi
    curl -fsS --retry 10 --retry-all-errors --retry-delay 1 "$AWS_ENDPOINT_URL/_floci/health" >/dev/null
    npm ci --no-audit --no-fund
    case "${OSTYPE:-}" in msys*) work=$(pwd -W);; *) work=$PWD;; esac
    MSYS_NO_PATHCONV=1 docker run --rm -v "$work:/work" -w /work rust:1.88-alpine sh -ec 'apk add --no-cache musl-dev zip; cargo test --locked --release --manifest-path handler/Cargo.toml; cargo build --locked --release --manifest-path handler/Cargo.toml; rm -f bootstrap.zip; zip -j bootstrap.zip handler/target/release/bootstrap'
    npm exec -- cdklocal bootstrap aws://000000000000/us-east-1
    npm run deploy
    ;;
  destroy)
    if [[ $(docker inspect --format '{{.State.Running}}' "$emulator" 2>/dev/null || true) == true ]]; then
      npm run destroy
      docker stop "$emulator"
    fi
    ;;
  *) printf 'Usage: bash local.sh deploy|destroy\n' >&2; exit 2 ;;
esac
