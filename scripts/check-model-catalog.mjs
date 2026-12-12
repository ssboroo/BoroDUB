import fs from "node:fs";
import assert from "node:assert/strict";

const catalog = JSON.parse(fs.readFileSync("model-manifests/catalog.example.json", "utf8"));
assert.equal(catalog.catalog_version, 1);
assert.ok(Array.isArray(catalog.models));

const ids = new Set();
for (const model of catalog.models) {
  assert.ok(model.id && !ids.has(model.id), "model IDs must be unique");
  ids.add(model.id);
  assert.ok(["asr","tts","translation","diarization","vad","separation","alignment","enhancement"].includes(model.task));
  assert.ok(["allowed","prohibited","conditional","unknown"].includes(model.commercial_use));
  assert.ok(["allowed","prohibited","conditional","unknown"].includes(model.redistribution));
  assert.ok(["candidate","manual-review","approved","rejected"].includes(model.status));
  if (model.status === "approved") {
    assert.match(model.sha256 ?? "", /^[a-fA-F0-9]{64}$/);
    assert.ok(Number.isInteger(model.size_bytes) && model.size_bytes > 0);
    assert.equal(model.commercial_use, "allowed");
    assert.equal(model.redistribution, "allowed");
  }
}
console.log("Model catalog validation passed.");
