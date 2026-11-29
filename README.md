# Serverless Device Registry API

[![CI](https://github.com/Joun-Mikhail/device-registry-serverless-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Joun-Mikhail/device-registry-serverless-api/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A REST API for registering and managing IoT devices (sensors, actuators, gateways, controllers), built on AWS Lambda, API Gateway (HTTP API) and DynamoDB. The infrastructure is defined with AWS SAM and deployed from GitHub Actions using OIDC, so no AWS keys are stored in the repository.

- [Browser demo](https://joun-mikhail.github.io/device-registry-serverless-api/app.html) — the device manager UI. By default it runs entirely in the page with the same validation rules as the API, and it can be pointed at a deployed API.
- [Project site](https://joun-mikhail.github.io/device-registry-serverless-api/) — API reference (OpenAPI) and the coverage report from the latest CI run.

**Status:** deployed. The `dev` stack is live in `eu-north-1` at `https://x2s7s7qre7.execute-api.eu-north-1.amazonaws.com/dev` (every route needs the API key), and all 12 integration tests pass against it. It is a time-boxed demo: an EventBridge Scheduler job deletes the stack on **2027-02-28**, and an AWS Budget caps the three months at $0.50. Unit and contract tests run against a mocked DynamoDB ([moto](https://github.com/getmoto/moto)), and the API can still be run locally without an AWS account.

## Architecture

```mermaid
flowchart LR
    Client["Client<br/>(curl, Postman, browser demo)"] -->|HTTPS + x-api-key| APIGW["API Gateway<br/>HTTP API"]
    APIGW --> Auth["Lambda authorizer<br/>(API key from SSM Parameter Store)"]
    APIGW --> Fns["5 Lambda functions<br/>create · get · list · update · delete"]
    Fns --> DDB[("DynamoDB<br/>on-demand, GSI on type + createdAt")]
    Fns -.->|JSON logs| CW["CloudWatch<br/>logs, alarms, dashboard"]
```

- **One Lambda per endpoint**, each with its own IAM policy. Read functions can't write.
- **Layers inside each function:** handler → validation → repository → model. Validation runs before any database call, and errors come back in one format (`400 VALIDATION_ERROR`, `404 NOT_FOUND`, `409 CONFLICT`, `500 INTERNAL_ERROR`) without stack traces.
- **Listing** uses cursor pagination (`limit` + `nextToken`). Filtering by `type` is a GSI query. The unfiltered list is still a paginated scan.
- **Logging:** every request writes one JSON log line with a request ID, route, status and latency, so it can be searched in CloudWatch Logs Insights.

The design decisions and their trade-offs are written up as short ADRs in [`docs/decisions/`](docs/decisions/), for example [one Lambda per endpoint](docs/decisions/0001-one-lambda-per-endpoint.md), [SAM over CDK/Terraform](docs/decisions/0002-sam-over-cdk-and-terraform.md) and [API key instead of Cognito](docs/decisions/0007-api-key-over-cognito.md). More diagrams are in [`docs/architecture.md`](docs/architecture.md).

## Live deployment

Captured on 2026-11-29 against the deployed stack. The commands and output are real; the API key is loaded from Parameter Store into the shell and never printed. How each image was produced is in [`docs/evidence/images/README.md`](docs/evidence/images/README.md).

**Integration tests against the live API.** 12 of 12 pass, including the two auth checks.

![Integration tests passing against the deployed stack](docs/evidence/images/live-integration-tests.png)

**Create, update, filter, and the error formats.** `201` on create, a `PATCH` that only changes `status`, a GSI-backed `type` filter with a `nextToken`, a `400 VALIDATION_ERROR` and a `404 NOT_FOUND`.

![curl session against the live API](docs/evidence/images/live-api-session.png)

**Authorizer and CORS.** No key gets `401` from API Gateway before the authorizer runs, a wrong key gets `403` from the authorizer, the real key gets `200`, and the preflight only allows the GitHub Pages origin.

![Requests without a key and with a wrong key are rejected](docs/evidence/images/live-api-auth.png)

**The browser client connected to the live API.** The [hosted UI](https://joun-mikhail.github.io/device-registry-serverless-api/app.html) talking to the real stack instead of its in-page demo backend.

![Browser client connected to the deployed API](docs/evidence/images/web-ui-live.png)

**CloudWatch.** Invocations and p99 duration from about 10 minutes of mixed traffic (485 requests), plus a Logs Insights query over the structured request logs. The ~2.5 s points at 12:25 are cold starts. Once warm, p99 stays under ~200 ms on every route, and there were no 5xx responses. The authorizer barely appears because API Gateway caches its decision for 5 minutes.

![CloudWatch metrics and Logs Insights for the live stack](docs/evidence/images/cloudwatch-live.png)

<details>
<summary>Deployed resources (CloudFormation, Lambda, DynamoDB, API Gateway routes)</summary>

![CloudFormation stack resources](docs/evidence/images/aws-stack.png)

![Lambda functions, DynamoDB table and API routes](docs/evidence/images/aws-resources.png)

</details>

## API

All routes require an `x-api-key` header. Requests without a valid key are rejected by the authorizer before they reach a handler.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/devices` | Create a device → `201` |
| `GET` | `/devices` | List devices. Query params: `limit` (1–100, default 25), `nextToken`, `type` |
| `GET` | `/devices/{deviceId}` | Get one device → `200` or `404` |
| `PATCH` | `/devices/{deviceId}` | Partial update, only the fields sent are changed |
| `DELETE` | `/devices/{deviceId}` | Delete a device → `200` or `404` |

Example:

```bash
curl -X POST "$API_URL/devices" \
  -H "x-api-key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"name": "Temp Sensor A", "type": "sensor", "location": "Floor 2"}'
```

```json
{
  "deviceId": "a3f1c2d4-8b5e-4f9a-bc12-d3e4f5a6b7c8",
  "name": "Temp Sensor A",
  "type": "sensor",
  "status": "active",
  "location": "Floor 2",
  "createdAt": "2026-03-01T10:30:00+00:00",
  "updatedAt": "2026-03-01T10:30:00+00:00"
}
```

**Device fields**

| Field | Rules |
| --- | --- |
| `name` | Required, 1–100 characters, trimmed |
| `type` | Required: `sensor`, `actuator`, `gateway` or `controller` |
| `status` | Optional: `active` (default), `inactive` or `maintenance` |
| `location` | Optional, up to 200 characters |
| `metadata` | Optional JSON object |
| `deviceId`, `createdAt`, `updatedAt` | Set by the service |

Unknown fields in a `PATCH` return `400`. The full contract is in [`docs/openapi.yaml`](docs/openapi.yaml), and there is a [Postman collection](docs/postman/device-registry.postman_collection.json).

## Run it locally

No AWS account needed. An in-memory DynamoDB replaces the real one, and the handlers are the same code that runs in Lambda.

```bash
git clone https://github.com/Joun-Mikhail/device-registry-serverless-api.git
cd device-registry-serverless-api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

python scripts/local_server.py --seed --api-key "demo-key"
curl -H "x-api-key: demo-key" http://127.0.0.1:8000/devices
```

## Tests

```bash
pytest                             # unit tests + coverage (fails below 91%)
pytest tests/contract --no-cov     # responses checked against docs/openapi.yaml
API_BASE_URL=https://... API_KEY=... pytest tests/integration --no-cov   # against a deployed stack
```

- **Unit tests (112):** validation, handlers, DynamoDB repository (moto), pagination, logging and the authorizer.
- **Contract tests (13):** the OpenAPI file is valid, and every handler response matches its schema.
- **Integration tests (12):** CRUD, validation, 404s and the two auth rejections, run against the real deployment. Skipped unless `API_BASE_URL` is set. Last run: 12/12 passed against the `eu-north-1` stack (see [Live deployment](#live-deployment)).

Current unit-test coverage is about 92%. The coverage report from the latest CI run is published on the [project site](https://joun-mikhail.github.io/device-registry-serverless-api/coverage/).

## CI/CD

- **`ci.yml`** runs on every push and pull request: unit tests with the 91% coverage gate, and `ruff`.
- **`deploy.yml`** runs the unit and contract tests and `detect-secrets`. Its deploy job (`sam build` + `sam deploy`) only runs when started manually, and it signs in to AWS through GitHub OIDC instead of stored keys.
- **`pages.yml`** publishes the project site and the coverage report.

Local pre-commit hooks (`ruff`, `detect-secrets`, YAML and whitespace checks) are in [`.pre-commit-config.yaml`](.pre-commit-config.yaml).

## Deploy to AWS

1. Create the API key once. CloudFormation can't create SecureString parameters, so a script does it; it generates a random key and never prints it:

   ```bash
   python scripts/create_api_key.py --region eu-north-1   # /device-registry/dev/api-key
   ```

2. Deploy, either with **Actions → Deploy → Run workflow** (after the one-time OIDC setup in [`docs/oidc-setup.md`](docs/oidc-setup.md)), or from your machine:

   ```bash
   sam build && sam deploy   # stack: device-registry-dev, region: eu-north-1 (samconfig.toml)
   ```

3. Read the key with `aws ssm get-parameter --with-decryption --name /device-registry/dev/api-key --query Parameter.Value --output text` and call the `ApiBaseUrl` stack output with it in `x-api-key`.

To remove everything: `sam delete --stack-name device-registry-dev`, then `aws ssm delete-parameter --name /device-registry/dev/api-key`. The DynamoDB table has `DeletionPolicy: Retain`, so delete it by hand if you don't need the data.

**Cost.** At demo traffic the stack costs close to nothing: Lambda, HTTP API and DynamoDB are pay-per-request, the key is a free standard-tier parameter ([ADR 0010](docs/decisions/0010-parameter-store-for-the-api-key.md)), and 3 alarms and 1 dashboard fit in CloudWatch's free allowance. The live demo has an AWS Budget of $0.50 for 2026-11-29 to 2027-02-28 with email alerts, and an EventBridge Scheduler job that deletes the stack and the key on 2027-02-28.

## Security notes

- Every route goes through a Lambda authorizer that compares the `x-api-key` header with a random key kept as a SecureString in SSM Parameter Store. The authorizer may only call `ssm:GetParameter` on that one parameter. The comparison is constant-time, and the authorizer denies the request if anything goes wrong.
- IAM permissions are set per function.
- Input is validated before any database call, and internal errors are logged but never returned to the caller.

## Known limitations

- **Time-boxed deployment.** The live stack is deleted automatically on 2027-02-28 to stay within budget. After that, redeploy with the steps above.
- **One shared API key** for all callers, so requests can't be traced to a specific client and revoking access means rotating the key for everyone. Per-client keys or a JWT authorizer would fix this.
- **Cold starts.** The first request to each function after it has been idle takes about 2.5 s (see the CloudWatch capture). Provisioned concurrency would remove that but isn't worth its cost for a demo.
- **The unfiltered list is a table scan.** It is paginated, but it still reads the whole table over many requests.
- The CloudWatch alarms are deployed but have not fired yet, and no notification address is configured (`AlarmEmail` is empty), so they only show in the console.

## Next steps

1. Per-client API keys or a JWT authorizer.
2. Replace the unfiltered scan with an index.
3. Add a test that asserts the CORS origin list, so it can't be widened by accident.

## License

[MIT](LICENSE) © 2026 Joun Mikhail
