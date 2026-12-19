// Runs inside the isolated FHIRsmith test container. Only synthetic terminology requests.
import { readFileSync } from "node:fs";
import { setTimeout as delay } from "node:timers/promises";

const routes = new Set(["metadata", "CodeSystem/$lookup", "CodeSystem/$validate-code", "ValueSet/$validate-code"]);
const probes = JSON.parse(readFileSync("/app/data/requests.json", "utf8"));
const mime = "application/fhir+json";

async function call(release, route, body) {
  if (!routes.has(route)) throw new Error("Unknown operation");
  const response = await fetch("http://127.0.0.1:3000/tx/" + release + "/" + route, {
    method: body ? "POST" : "GET",
    headers: { Accept: mime, "Content-Type": mime },
    body: body ? JSON.stringify(body) : undefined,
    redirect: "error",
    signal: AbortSignal.timeout(10000)
  });
  if (response.headers.get("content-type")?.split(";")[0] !== mime) throw new Error("Expected FHIR JSON");
  const chunks = [];
  let bytes = 0;
  for await (const chunk of response.body) {
    bytes += chunk.length;
    if (bytes > 1048576) throw new Error("Oversize FHIR response");
    chunks.push(chunk);
  }
  // Preserve raw JSON for duplicate-key detection by the caller.
  return [response.status, new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(chunks))];
}

for (const release of ["r4", "r5"]) {
  const deadline = Date.now() + 90000;
  for (;;) {
    try {
      const metadata = await call(release, "metadata");
      console.log(JSON.stringify([release, "metadata", ...metadata]));
      break;
    } catch (error) {
      if (error.cause?.code !== "ECONNREFUSED" || Date.now() >= deadline) throw error;
      await delay(250);
    }
  }
  for (const [key, route, body] of probes) {
    console.log(JSON.stringify([release, key, ...await call(release, route, body)]));
  }
}
