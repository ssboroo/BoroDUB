/// Live memory readings, in MiB. A zero total means the device could not be measured.
#[derive(Clone, Copy, Debug, Default)]
pub struct MemoryInfo {
    pub total_ram_mib: u64,
    pub available_ram_mib: u64,
    pub total_vram_mib: u64,
    pub free_vram_mib: u64,
    pub model_mib: u64,
    pub commit_available_mib: Option<u64>,
}

pub fn full_model_fits(model_mib: u64, free_vram_mib: u64, free_ram_mib: u64, commit_mib: Option<u64>) -> bool {
    let gpu_weights = free_vram_mib.saturating_sub(1536);
    let host_weights = model_mib.saturating_sub(gpu_weights);
    let host_need = host_weights.saturating_add(1536);
    free_ram_mib >= host_need && commit_mib.is_none_or(|headroom| headroom >= 1536)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum CacheMode { F16, Q8, F16Only }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct LaunchSettings {
    pub layers: i32,
    pub ctx: u32,
    pub ubatch: Option<u32>,
    pub batch: Option<u32>,
    pub cache: CacheMode,
}

fn cap(value: Option<u32>, limit: u32) -> Option<u32> {
    Some(value.unwrap_or(limit).min(limit))
}

impl MemoryInfo {
    pub(crate) fn constrained(self) -> bool {
        (self.total_ram_mib > 0 && (self.total_ram_mib <= 17 * 1024 || self.available_ram_mib <= 4 * 1024))
            || (self.total_vram_mib > 0 && (self.total_vram_mib <= 8704 || self.free_vram_mib <= 6144))
    }

    pub(crate) fn cpu_retry_allowed(self, vision: bool) -> bool {
        // CPU placement also needs room for the mapped 12B weights, KV cache and working buffers.
        let need = if self.model_mib > 0 { self.model_mib + if vision { 2560 } else { 1536 } } else if vision { 9216 } else { 8192 };
        (self.total_ram_mib == 0 || self.available_ram_mib >= need)
            && self.commit_available_mib.is_none_or(|commit| commit >= (if vision { 2560 } else { 1536 }))
    }
}

impl LaunchSettings {
    pub(crate) fn adaptive(mut self, memory: MemoryInfo, vision: bool) -> Self {
        if !memory.constrained() {
            return self;
        }
        let tight_ram = memory.total_ram_mib > 0 && memory.available_ram_mib <= 4096;
        self.ctx = self.ctx.min(if tight_ram { if vision { 6144 } else { 4096 } } else { 8192 });
        self.ubatch = cap(self.ubatch, if vision { 1024 } else if tight_ram { 128 } else { 256 });
        self.batch = cap(self.batch, if vision { 1024 } else if tight_ram { 256 } else { 512 });
        // Keep unrestricted (-1) automatic GPU placement for the first attempt.
        // llama.cpp measures actual GGUF tensors and free device memory. Explicit
        // layer limits are only used on recovery or when supplied by the caller.
        if self.layers == -1 && memory.total_vram_mib > 0 && memory.free_vram_mib < 512
            && memory.cpu_retry_allowed(vision) {
            self.layers = 0;
        }
        self
    }

    fn fewer_layers(self, memory: MemoryInfo, vision: bool) -> Option<i32> {
        if self.layers < 0 {
            let reserve = if vision { 1536 } else { 1024 };
            let initial = if memory.total_vram_mib > 0 { (memory.free_vram_mib.saturating_sub(reserve) / 160).clamp(1, 16) as i32 } else { 16 };
            Some(initial)
        }
        else if self.layers > 16 { Some(16) }
        else if self.layers > 8 { Some(8) }
        else if self.layers > 4 { Some(4) }
        else if self.layers > 2 { Some(2) }
        else if self.layers > 1 { Some(1) }
        else if self.layers == 1 && memory.cpu_retry_allowed(vision) { Some(0) }
        else { None }
    }

    /// An allocation failure is retried with strictly smaller settings, never on unrelated errors.
    /// Host OOM must not shift additional weights into RAM.
    pub(crate) fn next(self, memory: MemoryInfo, vision: bool, stderr: &str) -> Option<Self> {
        let log = stderr.to_ascii_lowercase();
        let gpu_oom = log.contains("cudamalloc failed: out of memory")
            || log.contains("cuda_error_out_of_memory")
            || log.contains("unable to allocate cuda0 buffer")
            || log.contains("failed to allocate cuda0 buffer");
        let host_oom = log.contains("failed to allocate cpu")
            || log.contains("unable to allocate cpu")
            || log.contains("std::bad_alloc")
            || log.contains("paging file is too small")
            || log.contains("failed to allocate compute buffer")
            || log.contains("failed to allocate buffer for kv cache")
            || (log.contains("ggml_backend_cpu_buffer_type_alloc_buffer") && log.contains("failed to allocate"));
        // Some builds or architectures do not implement quantized KV attention.
        // Try the same reduced settings with f16 once, without cycling back to Q8.
        if self.cache == CacheMode::Q8 && !gpu_oom && !host_oom &&
            (log.contains("cache-type") || log.contains("quantized") || log.contains("flash attn")
                || log.contains("flash attention") || log.contains("ggml_assert")) {
            return Some(Self { cache: CacheMode::F16Only, ..self });
        }
        if !gpu_oom && !host_oom {
            return None;
        }
        let mut next = self;
        // A model-weight allocation occurs before context/KV allocation: reducing context
        // cannot fix it. Reduce layers immediately instead of repeating an identical load.
        if gpu_oom && (log.contains("llama_model_load") || log.contains("unable to allocate cuda0 buffer")) {
            if let Some(layers) = self.fewer_layers(memory, vision) {
                return Some(Self { layers, ..self });
            }
            return None;
        }
        // SWA cache has a floor independent of the full context. Reduce prefill and,
        // on memory-related startup failures, also try an 8-bit K/V cache.
        let (ctx, ub, batch) = if vision {
            if self.ctx > 6144 { (6144, 1024, 1024) } else { (4096, 1024, 1024) }
        } else if self.ctx > 4096 || self.ubatch.unwrap_or(u32::MAX) > 128 || self.batch.unwrap_or(u32::MAX) > 256 {
            (4096, 128, 256)
        } else if self.ctx > 3072 || self.ubatch.unwrap_or(0) > 64 || self.batch.unwrap_or(0) > 128 {
            (3072, 64, 128)
        } else {
            (2048, 32, 64)
        };
        next.ctx = self.ctx.min(ctx);
        next.ubatch = cap(self.ubatch, ub);
        next.batch = cap(self.batch, batch);
        if (host_oom || next == self) && self.cache == CacheMode::F16 {
            next.cache = CacheMode::Q8;
        }
        if next != self {
            return Some(next);
        }
        // A host allocation failure must not move yet more GPU weights into RAM.
        if host_oom || !gpu_oom || self.layers == 0 {
            return None;
        }
        next.layers = self.fewer_layers(memory, vision)?;
        Some(next)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const GPU_OOM: &str = "allocating 4323.58 MiB on device 0: cudaMalloc failed: out of memory";
    const HOST_OOM: &str = "E ggml_backend_cpu_buffer_type_alloc_buffer: failed to allocate buffer of size 293601280 | E ggml_backend_buft_alloc_buffer_n_default: failed to allocate CPU buffer of size 293601280 | E llama_init_from_model: failed to initialize the context: failed to allocate buffer for kv cache";
    fn defaults() -> LaunchSettings {
        LaunchSettings { layers: -1, ctx: 12288, ubatch: None, batch: None, cache: CacheMode::F16 }
    }
    fn laptop(available: u64) -> MemoryInfo {
        MemoryInfo { total_ram_mib: 16087, available_ram_mib: available, total_vram_mib: 8187, free_vram_mib: 7068, model_mib: 6653, commit_available_mib: None }
    }
    #[test]
    fn constrained_laptop_starts_conservatively() {
        let text = defaults().adaptive(laptop(2388), false);
        assert_eq!(text, LaunchSettings { layers: -1, ctx: 4096, ubatch: Some(128), batch: Some(256), cache: CacheMode::F16 });
        let vision = defaults().adaptive(laptop(2388), true);
        assert_eq!(vision.ctx, 6144);
        assert_eq!(vision.ubatch, Some(1024));
    }
    #[test]
    fn exact_reported_swa_cpu_oom_gets_two_more_text_attempts() {
        let failed = LaunchSettings { layers: 8, ctx: 4096, ubatch: Some(128), batch: Some(256), cache: CacheMode::F16 };
        let smaller = failed.next(laptop(804), false, HOST_OOM).unwrap();
        assert_eq!(smaller, LaunchSettings { ctx: 3072, ubatch: Some(64), batch: Some(128), cache: CacheMode::Q8, ..failed });
        let smallest = smaller.next(laptop(804), false, HOST_OOM).unwrap();
        assert_eq!(smallest, LaunchSettings { ctx: 2048, ubatch: Some(32), batch: Some(64), ..smaller });
        assert_eq!(smallest.next(laptop(804), false, HOST_OOM), None);
    }
    #[test]
    fn unsupported_quantized_cache_falls_back_once_without_loop() {
        let first = defaults().adaptive(laptop(804), false).next(laptop(804), false, HOST_OOM).unwrap();
        let fallback = first.next(laptop(804), false, "quantized V cache not supported").unwrap();
        assert_eq!(fallback.cache, CacheMode::F16Only);
        let last = fallback.next(laptop(804), false, HOST_OOM).unwrap();
        assert_eq!(last.cache, CacheMode::F16Only);
        assert_eq!(last.next(laptop(804), false, HOST_OOM), None);
    }
    #[test]
    fn capable_machine_and_manual_lower_settings_are_preserved() {
        let m = MemoryInfo { total_ram_mib: 65536, available_ram_mib: 48000, total_vram_mib: 24576, free_vram_mib: 23000, model_mib: 6653, commit_available_mib: None };
        assert_eq!(defaults().adaptive(m, false), defaults());
        let manual = LaunchSettings { layers: 0, ctx: 2048, ubatch: Some(64), batch: Some(128), cache: CacheMode::F16 };
        assert_eq!(manual.adaptive(laptop(2300), false), manual);
        let mut constrained = laptop(8000);
        constrained.free_vram_mib = 3200;
        assert_eq!(defaults().adaptive(constrained, true).layers, -1);
        assert!(defaults().adaptive(constrained, true).fewer_layers(constrained, true).unwrap() < defaults().fewer_layers(laptop(8000), true).unwrap());
    }
    #[test]
    fn retry_sequence_is_bounded_and_keeps_vision_microbatch() {
        for vision in [false, true] {
            for available in [804, 11000] {
                let m = laptop(available);
                let mut current = defaults().adaptive(m, vision);
                let mut seen = vec![current];
                while let Some(next) = current.next(m, vision, GPU_OOM) {
                    assert!(!seen.contains(&next));
                    if vision { assert_eq!(next.ubatch, Some(1024)); }
                    assert!(next.ctx <= current.ctx);
                    seen.push(next);
                    assert!(seen.len() <= 12);
                    current = next;
                }
                assert_eq!(current.layers, if available == 804 { 1 } else { 0 });
            }
        }
    }
    #[test]
    fn exact_weight_oom_reduces_layers_without_repeating_context() {
        let mut mem = laptop(1000);
        let failed = LaunchSettings { layers: 8, ctx: 2048, ubatch: Some(32), batch: Some(64), cache: CacheMode::Q8 };
        let error = "cudaMalloc failed: out of memory | failed to allocate CUDA0 buffer of size 1728658816 | llama_model_load: error loading model: unable to allocate CUDA0 buffer";
        let four = failed.next(mem, false, error).unwrap();
        assert_eq!(four, LaunchSettings { layers: 4, ..failed });
        let two = four.next(mem, false, error).unwrap();
        let one = two.next(mem, false, error).unwrap();
        assert_eq!(one.layers, 1);
        assert_eq!(one.next(mem, false, error), None);
        mem.model_mib = 3195;
        mem.available_ram_mib = 5500;
        assert_eq!(one.next(mem, false, error).unwrap().layers, 0);
        mem.commit_available_mib = Some(128);
        assert_eq!(one.next(mem, false, error), None);
    }

    #[test]
    fn compact_model_prefers_auto_gpu_placement_when_it_fits() {
        let mut mem = laptop(2388);
        mem.model_mib = 3195;
        assert_eq!(defaults().adaptive(mem, false).layers, -1);
        assert_eq!(defaults().adaptive(mem, true).layers, -1);
        mem.free_vram_mib = 1800;
        assert_eq!(defaults().adaptive(mem, false).layers, -1);
        assert!(defaults().fewer_layers(mem, false).unwrap() <= 4);
    }

    #[test]
    fn hybrid_fit_accounts_for_both_devices_and_commit() {
        assert!(full_model_fits(6653, 6144, 5120, Some(4096)));
        assert!(!full_model_fits(6653, 6144, 804, Some(4096)));
        assert!(!full_model_fits(6653, 6144, 5120, Some(256)));
        assert!(full_model_fits(3195, 0, 6000, None));
    }

    #[test]
    fn unrelated_errors_are_not_retried() {
        for msg in ["bad GGUF", "failed to load model", "address in use"] {
            assert_eq!(defaults().next(laptop(1000), false, msg), None);
        }
    }
}
