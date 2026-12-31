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
    expect(p.engines).toEqual(["higgs-q4_k_m", "argos-mn", "parakeet"]);
    expect(p.options.asr_backend).toBe("cpu");
  });
  it("keeps dedicated Mongolian translation on all hardware", () => {
    expect(plan(8, [...models, "gemma-e2b"]).engines[1]).toBe("argos-mn");
    expect(plan(24, [...models, "gemma-e2b"]).engines[1]).toBe("argos-mn");
  });
  it("uses installed higher precision models on large GPUs", () => {
    expect(plan(24, models).engines).toEqual(["higgs", "argos-mn", "parakeet"]);
  });
  it("prefers installed variants and stays local without CUDA", () => {
    const p = plan(0, ["gemma-q5_0", "higgs-q6_k", "parakeet-ultra"]);
    expect(p.engines).toEqual(["higgs-q6_k", "argos-mn", "parakeet-ultra"]);
    expect(p.options.llm_provider).toBe("local");
    expect(p.options.tts_provider).toBe("local");
  });
});
