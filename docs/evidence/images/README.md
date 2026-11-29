# Captured evidence

Real captures, not mock-ups. Regenerate them by running the commands below.

| Image | What it shows | How it was produced |
|---|---|---|
| `api-session.png` | A real request/response session against the API — a successful create, a filtered paginated list, a validation rejection, and a 404. | `python scripts/local_server.py --seed`, then the `curl` commands shown in the image. Output is reproduced verbatim. |
| `api-auth.png` | The API refusing a request with no key and one with a wrong key, then serving a request that presents the right key. | `python scripts/local_server.py --seed --api-key "demo-key-abc123"`, then the `curl` commands shown. |
| `coverage-report.png` | The per-file coverage report. | `pytest tests/unit/ --cov=src --cov-report=html` |
| `web-ui-demo.png` | The device manager in demo mode, listing the example devices it seeds in the browser. | `docs/site/app.html` opened over a static server, captured with Playwright/Chromium at 1180px wide. |
| `web-ui-validation.png` | The same form rejecting an empty submission, showing the client-side mirror of the service's validation rules. | As above, after submitting the form with a whitespace-only name and no type. |

## Live deployment (2026-11-29, `eu-north-1`)

Captured against the real `device-registry-dev` stack. Terminal images are the
verbatim output of the commands shown, rendered with headless Chromium. The API
key was read from SSM Parameter Store into the process environment and never
printed; the commands reference it as `$API_KEY`. No account ID appears in any image.

| Image | What it shows | How it was produced |
|---|---|---|
| `live-integration-tests.png` | `tests/integration` passing 12/12 against the deployed API. | `API_BASE_URL=... API_KEY=... pytest tests/integration -v --no-cov` (local paths trimmed from the pytest header). |
| `live-api-session.png` | Create, partial update, filtered list with `nextToken`, a validation error and a 404 on the live API. | The `curl` commands shown, after seeding five example devices. |
| `live-api-auth.png` | `401` with no key, `403` with a wrong key, `200` with the real key, and the CORS preflight allowing only the GitHub Pages origin. | The `curl` commands shown. |
| `web-ui-live.png` | The hosted browser client connected to the live API. The key field is a password input. | `app.html` on GitHub Pages, connected through *Connect to a live API*, captured with Playwright at 1180px. |
| `cloudwatch-live.png` | Lambda invocations and p99 duration, and a Logs Insights summary by operation and status. | Charts from `cloudwatch get-metric-widget-image` (rendered by CloudWatch) after ~10 minutes of mixed traffic; the table is the result of the Logs Insights query printed above it. |
| `aws-stack.png` | Every resource in the CloudFormation stack and its status. | `aws cloudformation describe-stacks` / `describe-stack-resources`. |
| `aws-resources.png` | The six Lambda functions, the DynamoDB table and its GSI, a live item count, and the five routes all using the custom authorizer. | `aws lambda list-functions`, `dynamodb describe-table` / `scan --select COUNT`, `apigatewayv2 get-routes`. |

The API in `api-session.png` is running locally against an in-memory DynamoDB
(moto). The handler, validation, repository and model code exercised is exactly
the code that runs in Lambda; only the DynamoDB backend is simulated.
