import { Mail, Phone, Send } from "lucide-react";
import { useTranslation } from "react-i18next";
import { STUDIO } from "../lib/links";

export default function StudioContact() {
  const { t } = useTranslation();
  const item = "inline-flex items-center gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-2)] px-3 py-2 text-[13px] hover:border-[var(--color-accent)]";
  return (
    <section className="space-y-2">
      <h4 className="text-[14px] font-semibold">{STUDIO.name} · {t("prefs.contact")}</h4>
      <div className="flex flex-wrap gap-2 select-text">
        <a className={item} target="_blank" rel="noreferrer" href={"mailto:" + STUDIO.email}><Mail size={15} />{STUDIO.email}</a>
        <a className={item} target="_blank" rel="noreferrer" href={"https://t.me/" + STUDIO.telegram}><Send size={15} />{"@" + STUDIO.telegram}</a>
        <a className={item} target="_blank" rel="noreferrer" href={"tel:+976" + STUDIO.phone}><Phone size={15} />{STUDIO.phone}</a>
      </div>
    </section>
  );
}
