#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset AWS_PROFILE AWS_DEFAULT_PROFILE AWS_SESSION_TOKEN
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1 AWS_REGION=us-east-1 AWS_EC2_METADATA_DISABLED=true
export AWS_ENDPOINT_URL=http://127.0.0.1:14566 AWS_ENDPOINT_URL_S3=http://s3.localhost.localstack.cloud:14566
case "${1:-}" in
  deploy)
    npm ci --no-audit --no-fund
    case "${OSTYPE:-}" in msys*) work=$(pwd -W);; *) work=$PWD;; esac
    MSYS_NO_PATHCONV=1 docker run --rm -v "$work:/work" -w /work rust:1.88-alpine sh -ec 'apk add --no-cache musl-dev zip; cargo test --locked --manifest-path handler/Cargo.toml; cargo build --locked --release --manifest-path handler/Cargo.toml; rm -f bootstrap.zip; zip -j bootstrap.zip handler/target/release/bootstrap'
    npm exec -- cdklocal bootstrap aws://000000000000/us-east-1
    npm run deploy
    ;;
  destroy) npm run destroy ;;
  *) printf 'Usage: bash local.sh deploy|destroy\n' >&2; exit 2 ;;
esac
