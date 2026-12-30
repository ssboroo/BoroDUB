import { describe, expect, it } from "vitest";
import { localPlan } from "../src/lib/autoDub";
import type { SetupStatus } from "../src/lib/api";

const plan = (gb: number, ids: string[]) => localPlan({
  gpu: { cuda13Ok: gb > 0 },
  components: ids.map(id => ({ id, installed: true })),
} as unknown as SetupStatus, gb);

describe("local dubbing", () => {
  const models = ["gemma", "gemma-q8_0", "higgs", "higgs-q4_k_m", "parakeet", "audiocpp-cpu"];
  it("leaves room for translation on 8 GB", () => {
    const p = plan(8, models);
    expect(p.engines).toEqual(["higgs-q4_k_m", "gemma", "parakeet"]);
    expect(p.options.asr_backend).toBe("cpu");
  });
  it("uses the compact Gemma when installed on an 8 GB GPU", () => {
    expect(plan(8, [...models, "gemma-e2b"]).engines[1]).toBe("gemma-e2b");
    expect(plan(24, [...models, "gemma-e2b"]).engines[1]).toBe("gemma-q8_0");
  });
  it("uses installed higher precision models on large GPUs", () => {
    expect(plan(24, models).engines).toEqual(["higgs", "gemma-q8_0", "parakeet"]);
  });
  it("prefers installed variants and stays local without CUDA", () => {
    const p = plan(0, ["gemma-q5_0", "higgs-q6_k", "parakeet-ultra"]);
    expect(p.engines).toEqual(["higgs-q6_k", "gemma-q5_0", "parakeet-ultra"]);
    expect(p.options.llm_provider).toBe("local");
    expect(p.options.tts_provider).toBe("local");
  });
});
