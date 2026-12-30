(() => {
  "use strict";
  const status = document.getElementById("release-status");
  const link = document.getElementById("installer-link");
  const checksum = document.getElementById("checksum-link");
  const heading = document.getElementById("download-version");
  const versions = ["4.6.9", "4.6.8", "4.6.7", "4.6.6", "4.6.5", "4.6.4"];
  const name = "RainyDUB-Setup-x64.exe";
  async function find(version) {
    const tag = "v" + version;
    const base = "https://github.com/ssboroo/BoroDUB/releases/download/" + tag + "/";
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8500);
    try {
      const response = await fetch("https://api.github.com/repos/ssboroo/BoroDUB/releases/tags/" + tag, {signal:controller.signal, headers:{Accept:"application/vnd.github+json"}});
      if (!response.ok) return false;
      const release = await response.json();
      const asset = release.assets?.find(a => a.name === name && a.state === "uploaded" && a.browser_download_url === base + name && Number.isFinite(a.size) && a.size > 0);
      if (release.tag_name !== tag || release.draft || release.prerelease || !asset) return false;
      link.href = asset.browser_download_url;
      link.textContent = "Windows суулгагч татах · " + (asset.size / 1048576).toFixed(1) + " МБ";
      link.hidden = false;
      if (heading) heading.textContent = "RainyDUB " + version;
      status.textContent = version === versions[0] ? "RainyDUB " + version + " татахад бэлэн. Ашиглахад лиценз шаардлагатай." :  "4.6.9 шинэчлэл бэлтгэгдэж байна. " + version + " хувилбарыг татах боломжтой.";
      const hash = release.assets.find(a => a.name === "SHA256SUMS.txt" && a.state === "uploaded" && a.browser_download_url === base + "SHA256SUMS.txt");
      if (hash) { checksum.href = hash.browser_download_url; checksum.hidden = false; }
      return true;
    } catch { return false; } finally { clearTimeout(timeout); }
  }
  (async () => {
    for (const version of versions) if (await find(version)) return;
    status.textContent = "Суулгагчийн төлөвийг түр шалгах боломжгүй байна. Хуудсаа дахин ачаална уу.";
  })();
})();
