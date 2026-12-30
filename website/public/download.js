(() => {
  "use strict";
  const status = document.getElementById("release-status");
  const link = document.getElementById("installer-link");
  const checksum = document.getElementById("checksum-link");
  const base = "https://github.com/ssboroo/BoroDUB/releases/download/v4.6.3/";
  const name = "RainyDUB-Setup-x64.exe";
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8500);
  fetch("https://api.github.com/repos/ssboroo/BoroDUB/releases/tags/v4.6.3", {signal:controller.signal, headers:{Accept:"application/vnd.github+json"}})
    .then(async response => {
      if (response.status === 404) {
        status.textContent = "4.6.3 суулгагчийн баталгаажуулалт дуусмагц татах товч нээгдэнэ.";
        return;
      }
      if (!response.ok) throw new Error("release unavailable");
      const release = await response.json();
      const asset = release.assets?.find(a => a.name === name && a.state === "uploaded" && a.browser_download_url === base + name && Number.isFinite(a.size) && a.size > 0);
      if (release.tag_name !== "v4.6.3" || release.draft || release.prerelease || !asset) {
        status.textContent = "Суулгагч хараахан нийтлэгдээгүй байна.";
        return;
      }
      link.href = asset.browser_download_url;
      link.textContent = "Windows суулгагч татах · " + (asset.size / 1048576).toFixed(1) + " МБ";
      link.hidden = false;
      status.textContent = "RainyDUB 4.6.3 татахад бэлэн. Ашиглахад лиценз шаардлагатай.";
      const hash = release.assets.find(a => a.name === "SHA256SUMS.txt" && a.state === "uploaded" && a.browser_download_url === base + "SHA256SUMS.txt");
      if (hash) { checksum.href = hash.browser_download_url; checksum.hidden = false; }
    })
    .catch(() => { status.textContent = "Суулгагчийн төлөвийг түр шалгах боломжгүй байна. Хуудсаа дахин ачаална уу."; })
    .finally(() => clearTimeout(timeout));
})();