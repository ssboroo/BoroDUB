import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Download, Loader2, Play, RefreshCw, AudioLines } from "lucide-react";
import { api, slot } from "../lib/api";

const MODELS = [
  { id: "omnivoice", key: "ttsVariant.omniVoice" },
  { id: "omnivoice-khalkha", key: "ttsVariant.omniKhalkha" },
  { id: "kitten-mn", key: "ttsVariant.kittenTeacher" },
] as const;
type Device = "gpu" | "cpu";
type ModelStatus = Awaited<ReturnType<typeof api.mnVoiceStatus>>;
type Props = { standard?: boolean; voice?: string; onVoice?: (name: string) => void; onBusy?: (busy: boolean) => void; onChanged?: () => void };

export default function MnVoicePanel({ standard, voice, onVoice, onBusy, onChanged }: Props) {
  const { t } = useTranslation();
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [engine, setEngine] = useState("");
  const [device, setDevice] = useState<Device>("cpu");
  const [consent, setConsent] = useState(false);
  const [voices, setVoices] = useState<string[]>([]);
  const [picked, setPicked] = useState("");
  const [job, setJob] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState("");
  const [failure, setFailure] = useState("");
  const [preview, setPreview] = useState("");
  const effective = engine || MODELS.find(m => status?.engines.some(s => s.id === m.id && s.installed))?.id || "omnivoice";
  const info = status?.engines.find(s => s.id === effective);
  const selection = voice ?? picked;
  const chooseVoice = (name: string) => { setPicked(name); onVoice?.(name); setPreview(""); };
  const refresh = async () => {
    const [s,c,v] = await Promise.all([api.mnVoiceStatus(),api.capabilities(),api.voices()]);
    setStatus(s);
    const selected = slot(c.selection,"tts") ?? "";
    setEngine(MODELS.some(m => m.id === selected) ? selected : "");
    setConsent(slot(c.selection,"mn_voice_consent") === "1");
    setDevice(slot(c.selection,"tts_backend") === "gpu" ? "gpu" : "cpu");
    setVoices(v.voices.filter(n => n.startsWith("Rainy MN ")));
  };
  useEffect(() => { refresh().catch(e => setFailure(String(e))); }, []);
  const run = async (task: () => Promise<{ job_id: string }>, after?: () => Promise<void>) => {
    setBusy(true); onBusy?.(true); setFailure(""); setDetail(""); setPreview("");
    try {
      const r = await task(); setJob(r.job_id);
      await api.watchJob(r.job_id,e => { if (e.type === "progress" && e.msg) setDetail(e.msg); });
      await after?.(); await refresh(); onChanged?.();
    } catch (e) { setFailure(String(e)); }
    finally { setJob(null); setBusy(false); onBusy?.(false); }
  };
  const chooseEngine = async (id: string) => {
    setFailure(""); setPreview(""); setEngine(id); onBusy?.(true); setBusy(true);
    try { await api.setSelection("tts",id || "q4_k_m"); onChanged?.(); }
    catch (e) { setFailure(String(e)); await refresh().catch(() => {}); }
    finally { setBusy(false); onBusy?.(false); }
  };
  const chooseDevice = async (v: Device) => {
    setDevice(v); setPreview("");
    try { await api.setSelection("tts_backend",v); onChanged?.(); } catch (e) { setFailure(String(e)); }
  };
  const install = () => run(() => api.mnVoiceInstall(effective,device),async () => {
    await api.setSelection("tts",effective); await api.setSelection("tts_backend",device);
    await api.setSelection("tts_provider","local");
  });
  const previewVoice = () => run(() => api.mnVoicePreview(effective,selection || voices[0] || ""),async () => {
    setPreview(api.mnVoicePreviewUrl(effective,Date.now()));
  });
  return <section className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-2)] p-3 space-y-2 min-w-0">
    <div className="flex items-center justify-between gap-2">
      <span className="text-[13px] font-semibold inline-flex gap-2 items-center"><AudioLines size={16} className="text-[var(--color-accent)]" />{t("ttsVariant.mnResearch")}</span>
      <button type="button" onClick={() => refresh().catch(e => setFailure(String(e)))} disabled={busy} title={t("common.check")}><RefreshCw size={15}/></button>
    </div>
    <select aria-label={t("ttsVariant.mnResearch")} value={engine} disabled={busy} onChange={e => void chooseEngine(e.target.value)}
      className="w-full min-w-0 rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-2 text-xs">
      <option value="">{t(standard ? "ttsVariant.mnStandard" : "settings.auto")}</option>
      {MODELS.map(m => <option key={m.id} value={m.id}>{t(m.key)} · {t(status?.engines.find(s => s.id === m.id)?.installed ? "setup.installed" : "setup.missing")}</option>)}
    </select>
    <div className="flex flex-wrap items-center gap-2">
      <label className="flex items-center gap-2 text-xs">
        {t("mnVoice.device")}
        <select value={device} disabled={busy} onChange={e => void chooseDevice(e.target.value === "gpu" ? "gpu" : "cpu")}
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
          <option value="cpu">{t("mnVoice.cpu")}</option><option value="gpu">{t("mnVoice.gpu")}</option>
        </select>
      </label>
      <span className="text-xs text-[var(--color-muted)]">{info?.device ? info.device.toUpperCase() : ""}</span>
      <button type="button" disabled={busy || !status?.supported} onClick={() => void install()}
        className="inline-flex gap-1.5 items-center rounded-md border border-[var(--color-border)] px-2.5 py-1.5 text-xs font-semibold disabled:opacity-40">
        {busy ? <Loader2 size={14} className="animate-spin" /> : <Download size={14}/>}
        {t(info?.installed ? "mnVoice.repair" : "setup.downloadOne")}
      </button>
    </div>
    <p className="text-[11px] leading-snug text-[var(--color-muted)]">{t("ttsVariant.mnResearchHint")}</p>
    {effective === "omnivoice-khalkha" ? <p className="text-xs text-[var(--color-muted)]">{t("mnVoice.fixed")}</p> : <>
      <label className="flex items-start gap-2 text-xs">
        <input type="checkbox" checked={consent} disabled={busy} onChange={async e => {
          const checked = e.target.checked;
          try { await api.setSelection("mn_voice_consent",checked ? "1" : "0"); setConsent(checked); } catch (err) { setFailure(String(err)); }
        }} />
        <span>{t("ttsVariant.mnConsent")}</span>
      </label>
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy || !status?.engines.some(s => s.id === "omnivoice" && s.installed)}
          onClick={() => void run(() => api.mnVoicePresets(device))}
          className="rounded-md border border-[var(--color-border)] px-2 py-1.5 text-xs disabled:opacity-40">{t("mnVoice.makeVoices")}</button>
        <select aria-label={t("mnVoice.pickVoice")} value={selection} disabled={busy} onChange={e => chooseVoice(e.target.value)}
          className="flex-1 min-w-0 rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] p-1.5 text-xs">
          <option value="">{t("mnVoice.autoVoices")}</option>
          {voices.map(name => <option key={name} value={name}>{name}</option>)}
        </select>
      </div>
      {selection && voices.includes(selection) && <audio className="w-full h-8" controls preload="none" src={api.voiceSampleUrl(selection)} />}
    </>}
    <button type="button" disabled={busy || !info?.installed || (effective !== "omnivoice-khalkha" && (!consent || !voices.length))}
      onClick={() => void previewVoice()} className="inline-flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-2.5 py-1.5 text-xs disabled:opacity-40">
      <Play size={13}/>{t("mnVoice.test")}
    </button>
    {preview && <audio className="w-full h-9" controls autoPlay src={preview}/>}
    {busy && <div className="flex items-start gap-2 text-xs"><Loader2 size={15} className="animate-spin shrink-0"/><span className="break-words min-w-0">{detail || t("setup.downloading")}</span>
      {job && <button type="button" className="shrink-0 underline" onClick={() => api.cancelJob(job).catch(e => setFailure(String(e)))}>{t("common.cancel")}</button>}
    </div>}
    {failure && <pre role="alert" className="whitespace-pre-wrap break-all max-h-40 overflow-auto text-xs text-[var(--color-warn)]">{failure}</pre>}
  </section>;
}
