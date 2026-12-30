# Floci runtime probe

From this directory, with Docker Desktop, Node/npm and Bash:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -d --name dataplatform-floci-probe \
  -p 127.0.0.1:14566:4566 \
  -e FLOCI_STORAGE_MODE=persistent -e FLOCI_STORAGE_PERSISTENT_PATH=/app/data \
  -v dataplatform-floci-probe:/app/data -v /var/run/docker.sock:/var/run/docker.sock \
  floci/floci:2.7.0
curl -fsS --retry 8 --retry-all-errors http://127.0.0.1:14566/_floci/health
bash local.sh deploy
api=$(node -p 'require("./outputs.json").DataplatformFlociProbe.ApiId')
curl -fsS -X POST "http://$api.execute-api.localhost.localstack.cloud:14566/probe"
docker restart dataplatform-floci-probe
curl -fsS --retry 8 --retry-all-errors http://127.0.0.1:14566/_floci/health
curl -fsS -X POST "http://$api.execute-api.localhost.localstack.cloud:14566/probe"
bash local.sh destroy
```

The first invocation returns counter `1`; the first after restart returns `2`. Deploying again after destroy starts at `1`. The probe uses Docker Desktop's `host.docker.internal` for Lambda-to-DynamoDB calls. It is not a production handler or an IAM validation test.

To remove the dedicated emulator and bootstrap state as well: `docker stop dataplatform-floci-probe && docker volume rm dataplatform-floci-probe`.
