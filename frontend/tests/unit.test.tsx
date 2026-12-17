import { test } from "node:test";
import assert from "node:assert/strict";
import { renderToStaticMarkup as html } from "react-dom/server";
import {
  checkFile,
  validateSnapshot,
  Client,
  type Simulation,
  type Evidence,
} from "../src/services/api";
import { Impact, EvidenceList } from "../src/components/Visual";
import { Timeline } from "../src/components/Intelligence";

test("file bounds are inclusive and extension is enforced", () => {
  checkFile(new File([new Uint8Array(65536)], "file.CSV"));
  for (const file of [
    new File(["x"], "a.csv.exe"),
    new File([], "empty.json"),
    new File([new Uint8Array(65537)], "a.csv"),
  ])
    assert.throws(() => checkFile(file));
});
test("a missing or stale snapshot is never accepted", () => {
  assert.throws(() => validateSnapshot("", { snapshot_hash: "" }));
  assert.throws(() => validateSnapshot("a", { snapshot_hash: "b" }));
  validateSnapshot("a", { snapshot_hash: "a" });
});
test("no automatic mutation retries, server details withheld", async (t) => {
  const send = t.mock.method(
    globalThis,
    "fetch",
    async () => new Response("untrusted error", { status: 403 }),
  );
  await assert.rejects(
    new Client().request("/test", new AbortController().signal, {}),
    /^Error: Operation not authorized\.$/,
  );
  assert.equal(send.mock.callCount(), 1);
});
test("metrics render exact zeroes and indeterminate outcomes separately", () => {
  const data: Simulation = {
    failed_dependency_ids: ["x"],
    duration_hours: 1,
    affected_institution_ids: [],
    affected_vendor_ids: [],
    unavailable_service_instance_ids: [],
    critical_service_instance_ids: [],
    indeterminate_service_instance_ids: ["y"],
    criticality_weighted_impact: 0,
    dependency_paths: [],
    limitations: [],
    evidence_ids: [],
  };
  const result = html(<Impact data={data} />);
  assert.match(result, /Weighted impact<\/small><strong>0/);
  assert.match(result, /Indeterminate<\/small><strong>1/);
});
test("register evidence stays inert", () => {
  const item = {
    description: "<script>prompt()</script>",
    evidence_id: "test",
    source_type: "user",
    source_path: "file",
    verification_status: "UNKNOWN",
  } as Evidence;
  const result = html(<EvidenceList items={[item]} />);
  assert.ok(!result.includes("<script>") && result.includes("&lt;script&gt;"));
});
test("absent events never create live telemetry", () => {
  const result = html(<Timeline events={[]} />);
  assert.match(result, /No recorded spans/);
  assert.match(result, /Completed replay/);
});
