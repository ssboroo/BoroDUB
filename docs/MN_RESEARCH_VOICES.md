## In-app installation (4.7.4+)

Open the Mongolian voice panel in the start screen or Settings. Choose an engine and CPU or NVIDIA GPU, then Download/Repair. The app invokes the packaged setup job, installs prerequisites using Windows App Installer (winget) if necessary, and displays the setup log. Internet and adequate storage are required for this first setup. If winget is unavailable, install Python 3.11 x64 and Git manually, then retry. Choose Create four Mongolian voices after OmniVoice is installed; synthetic references can be previewed and assigned to speakers. Khalkha LoRA is a single fixed voice. Only authorized reference voices and noncommercial model use are allowed.

# RainyDUB noncommercial research voices

The application is free, requires no activation and is intended for noncommercial use. The upstream MIT source license remains intact. Model weights have their own CC BY-NC terms: do not use these voices or their generated audio commercially. Credit the model authors; only clone a voice when you have permission and disclose that audio is synthetic.

| Engine | Source | Behavior |
|---|---|---|
| OmniVoice 0.6B | https://huggingface.co/k2-fsa/OmniVoice | Multispeaker cloning; needs a permitted reference and transcript |
| Khalkha LoRA | https://huggingface.co/khanddorj/omnivoice-khalkha-lora | One fixed male narrator, no reference; limited bandwidth |
| Kitten Teacher MN | https://huggingface.co/sergei10a/mongolian-tts-voice-clone-kitten-teacher | Mongolian phoneme model; needs a permitted clean reference |

## Optional offline setup (Windows)

Install Python 3.11 (64-bit) and Git before running the packaged `tools/mn-tts/install.ps1` script from the installed RainyDUB directory. CUDA requires a compatible NVIDIA driver. For the CPU-only runtime pass `-Device CPU`; choose a single engine with `-Engine OmniVoice`, `Khalkha` or `Kitten`. The default downloads all three. A substantial download and free disk space are required. The script creates isolated virtual environments and stores downloaded model revisions. The existing compact installer does not bundle PyTorch or these weights.

Automatic Mongolian dubbing selects the fixed Khalkha narrator unless a research engine was explicitly selected. For different character voices choose Kitten Teacher or OmniVoice in model settings and enable the reference permission switch only if you have permission for all reference voices used. Use Mongolian as target language. The worker expands digits, currency and Latin letter sequences into Mongolian spoken forms for Khalkha and Kitten. Verify proper names and specialized terms in the editor. Select CPU or GPU independently of translation. Vulkan is not supported by the research runtime.

The model process runs offline per utterance, with an explicit error if it cannot synthesize. Initial loading per line is slower than a resident model; native speaker listening and a real full-video quality test are still required. Do not treat these engines as production validated.

The models are not downloaded in the native app manifest because the optional PyTorch environment and model snapshots are provisioned by the separate script. Never copy model weights or voice references into Git.
