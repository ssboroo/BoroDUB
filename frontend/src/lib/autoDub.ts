import { api, type SetupStatus } from "./api";

export function localPlan(status: Pick<SetupStatus, "components" | "gpu">, vram: number) {
  const installed = new Set(status.components.filter(c => c.installed).map(c => c.id));
  const light = vram < 11;
  const device = status.gpu.cuda13Ok && vram >= 7 ? "gpu" : "auto";
  const asr = light && installed.has("audiocpp-cpu") ? "cpu" : device;
  const choose = (list: string[]) => list.find(id => installed.has(id)) ?? list[0];
  const voices = ["higgs-q4_k_m","higgs-q6_k","higgs"];
  const ranked = (models: string[], level: number) => [
    ...models.slice(0,level+1).reverse(), ...models.slice(level+1)
  ];
  const voice = choose(ranked(voices, light ? 0 : vram < 15 ? 1 : 2));
  const mt = "argos-mn";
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

export async function prepareLocalDub(installMessage = "Mongolian voice model is not installed") {
  const [status, {hardware}] = await Promise.all([api.setupStatus(), api.hwPresets()]);
  const plan = localPlan(status, hardware.totalVramGb);
  const current = (await api.capabilities()).selection;
  const ready = await api.mnVoiceStatus();
  const ids = ["omnivoice", "omnivoice-khalkha", "kitten-mn"];
  const selected = String(current?.tts ?? "");
  const engine = ids.includes(selected) ? selected : ids.find(id => ready.engines.some(v => v.id === id && v.installed));
  if (!engine || !ready.engines.some(v => v.id === engine && v.installed)) throw new Error(installMessage);
  const runtime = ready.engines.find(v => v.id === engine);
  if (current?.tts !== engine) await api.setSelection("tts", engine);
  if (runtime?.device === "cpu" && current?.tts_backend === "gpu") await api.setSelection("tts_backend", "cpu");
  for (const [key,value] of Object.entries(plan.options)) {
    if (key === "tts_backend") continue;
    if (current?.[key] !== value) await api.setSelection(key,value);
  }
  for (const [index, id] of plan.engines.entries()) {
    if (index === 0) continue;
    await api.selectModel(id);
  }
  return engine;
}
