import { expect, test } from "@playwright/test";

const apiPort = process.env.E2E_API_PORT ?? "8010";

test("API health and readiness respond on the isolated e2e database", async ({ request }) => {
  const health = await request.get(`http://127.0.0.1:${apiPort}/api/v1/health`, {
    headers: { "X-Request-Id": "e2e-health-01" },
  });
  expect(health.ok()).toBeTruthy();
  expect(await health.json()).toMatchObject({
    status: "ok",
    service: "businessos-api",
    requestId: "e2e-health-01",
  });

  const ready = await request.get(`http://127.0.0.1:${apiPort}/api/v1/ready`, {
    headers: { "X-Request-Id": "e2e-ready-01" },
  });
  expect(ready.ok()).toBeTruthy();
  expect(await ready.json()).toMatchObject({
    status: "ready",
    database: "ok",
    requestId: "e2e-ready-01",
  });
});
