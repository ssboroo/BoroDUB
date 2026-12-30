// Внешние ссылки студии: репозиторий, ишью, лицензии, автор и поддержка.
const REPO = "https://github.com/ssboroo/BoroDUB";

export const LINKS = {
  repo: REPO,
  issues: `${REPO}/issues`,
  releases: `${REPO}/releases`,
  license: `${REPO}/blob/main/LICENSE`,
  modelLicenses: `${REPO}#license`,
};

/**
 * GitHub's choice of forms (bug, idea, question) with what the studio knows passed along: the keys are the `id`s
 * of the text fields in `.github/ISSUE_TEMPLATE/*.yml`, and the chosen form fills a field from the query
 * parameter of the same name.
 */
export function issueReportUrl(version: string, gpu?: { name?: string | null; driverVersion?: string | null } | null): string {
  const query = new URLSearchParams({ version });
  const agent = navigator.userAgent;
  const os = /Windows/.test(agent) ? "Windows" : /Mac OS X|Macintosh/.test(agent) ? "macOS" : /Linux/.test(agent) ? "Linux" : "";
  if (os) query.set("os", os);
  if (gpu?.name) query.set("gpu", gpu.driverVersion ? `${gpu.name}, driver ${gpu.driverVersion}` : gpu.name);
  return `${REPO}/issues/new/choose?${query.toString()}`;
}

/** Names of timoncool's programs by the id they register with, for "taken from ...". */
export const PROGRAM_NAMES: Record<string, string> = {
  yue2: "YuE2 Studio",
  minimax: "MiniMax Music3 Studio",
  ace: "ACE-Step Studio",
  dub: "RainyDUB",
  dungeon: "Dungeon Ultimate",
  bulka: "Bulka",
};

export const STUDIO = {
  name: "Rainy Studio",
  email: "business@rainy.studio",
  telegram: "boroobro",
  phone: "90220101",
} as const;
