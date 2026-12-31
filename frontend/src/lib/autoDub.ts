import { api, type SetupStatus } from "./api";

export function localPlan(status: Pick<SetupStatus, "components" | "gpu">, vram: number) {
  const installed = new Set(status.components.filter(c => c.installed).map(c => c.id));
  const light = vram < 11;
  const device = status.gpu.cuda13Ok && vram >= 7 ? "gpu" : "auto";
  const asr = light && installed.has("audiocpp-cpu") ? "cpu" : device;
  const choose = (list: string[]) => list.find(id => installed.has(id)) ?? list[0];
  const voices = ["higgs-q4_k_m","higgs-q6_k","higgs"];
  const translation = ["gemma","gemma-q5_0","gemma-q6_k","gemma-q8_0"];
  const ranked = (models: string[], level: number) => [
    ...models.slice(0,level+1).reverse(), ...models.slice(level+1)
  ];
  const voice = choose(ranked(voices, light ? 0 : vram < 15 ? 1 : 2));
  const mt = choose(light ? ["gemma-e2b", ...translation] : [...ranked(translation, vram < 15 ? 1 : vram < 22 ? 2 : 3), "gemma-e2b"]);
  const recognition = choose(["crisperwhisper-turbo","parakeet","parakeet-ultra"]);
  return {
    engines: [voice,mt,recognition],
    options: {
      or_asr_on:"0", or_tts_on:"0", or_llm_on:"0", or_vision_on:"0",
      llm_provider:"local", vision_provider:"local", tts_provider:"local",
      local_backend:device, tts_backend:device, asr_backend:asr,
      sep_backend:device, diar_backend:device, auto_shorten:"1", speech_rate_on:"1",
    },
  };
}

export async function prepareLocalDub() {
  const [status, {hardware}] = await Promise.all([api.setupStatus(), api.hwPresets()]);
  const plan = localPlan(status, hardware.totalVramGb);
  const current = (await api.capabilities()).selection;
  const research = ["omnivoice", "omnivoice-khalkha", "kitten-mn"].includes(String(current?.tts));
  for (const [key,value] of Object.entries(plan.options)) {
    if (research && key === "tts_backend") continue;
    if (current?.[key] !== value) await api.setSelection(key,value);
  }
  for (const [index, id] of plan.engines.entries()) {
    if (research && index === 0) continue;
    await api.selectModel(id);
  }
}
