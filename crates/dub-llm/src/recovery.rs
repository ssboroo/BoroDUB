/// Live memory readings, in MiB. A zero total means the device could not be measured.
#[derive(Clone, Copy, Debug, Default)]
pub struct MemoryInfo {
    pub total_ram_mib: u64,
    pub available_ram_mib: u64,
    pub total_vram_mib: u64,
    pub free_vram_mib: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct LaunchSettings {
    pub layers: i32,
    pub ctx: u32,
    pub ubatch: Option<u32>,
    pub batch: Option<u32>,
}

fn cap(value: Option<u32>, limit: u32) -> Option<u32> {
    Some(value.unwrap_or(limit).min(limit))
}

impl MemoryInfo {
    pub(crate) fn constrained(self) -> bool {
        (self.total_ram_mib > 0 && (self.total_ram_mib <= 17 * 1024 || self.available_ram_mib <= 4 * 1024))
            || (self.total_vram_mib > 0 && (self.total_vram_mib <= 8704 || self.free_vram_mib <= 6144))
    }

    fn cpu_retry_allowed(self, vision: bool) -> bool {
        // CPU placement also needs room for the mapped 12B weights, KV cache and working buffers.
        self.total_ram_mib == 0 || self.available_ram_mib >= (if vision { 9216 } else { 8192 })
    }
}

impl LaunchSettings {
    pub(crate) fn adaptive(mut self, memory: MemoryInfo, vision: bool) -> Self {
        if !memory.constrained() {
            return self;
        }
        self.ctx = self.ctx.min(8192);
        self.ubatch = cap(self.ubatch, if vision { 1024 } else { 256 });
        self.batch = cap(self.batch, if vision { 1024 } else { 512 });
        if self.layers != 0 && memory.total_vram_mib > 0 && memory.free_vram_mib <= 8192 {
            // A conservative upper bound, not a claim about exact llama.cpp tensor allocations.
            // Keep room for the KV cache, compute buffers, the projector and Windows display.
            let reserve = if vision { 2304 } else { 1792 };
            let ceiling = (memory.free_vram_mib.saturating_sub(reserve) / 160).clamp(1, 24) as i32;
            self.layers = if self.layers < 0 { ceiling } else { self.layers.min(ceiling) };
        }
        self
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
            || log.contains("failed to allocate compute buffer");
        if !gpu_oom && !host_oom {
            return None;
        }
        let mut next = self;
        next.ctx = self.ctx.min(if vision { 6144 } else { 4096 });
        next.ubatch = cap(self.ubatch, if vision { 1024 } else { 128 });
        next.batch = cap(self.batch, if vision { 1024 } else { 256 });
        // Try a smaller context with the same GPU placement first. Moving layers to RAM is
        // particularly undesirable when the host has little memory left.
        if next != self {
            return Some(next);
        }
        if !gpu_oom || self.layers == 0 {
            return None;
        }
        next.layers = if self.layers < 0 || self.layers > 16 { 16 }
            else if self.layers > 8 { 8 }
            else if memory.cpu_retry_allowed(vision) { 0 }
            else { return None; };
        Some(next)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const OOM: &str = "allocating 4323.58 MiB on device 0: cudaMalloc failed: out of memory";
    fn defaults() -> LaunchSettings {
        LaunchSettings { layers: -1, ctx: 12288, ubatch: None, batch: None }
    }
    fn laptop(available: u64) -> MemoryInfo {
        MemoryInfo { total_ram_mib: 16087, available_ram_mib: available, total_vram_mib: 8187, free_vram_mib: 7068 }
    }

    #[test]
    fn reported_laptop_gets_smaller_context_and_prefill_for_both_modes() {
        let text = defaults().adaptive(laptop(2388), false);
        assert_eq!(text, LaunchSettings { layers: 24, ctx: 8192, ubatch: Some(256), batch: Some(512) });
        let vision = defaults().adaptive(laptop(2388), true);
        assert_eq!(vision, LaunchSettings { layers: 24, ctx: 8192, ubatch: Some(1024), batch: Some(1024) });
    }

    #[test]
    fn free_vram_changes_the_layer_budget() {
        let mut m = laptop(8000);
        m.free_vram_mib = 3200;
        assert!(defaults().adaptive(m, true).layers < defaults().adaptive(laptop(8000), true).layers);
    }

    #[test]
    fn capable_machine_is_unchanged_and_manual_lower_limits_are_preserved() {
        let m = MemoryInfo { total_ram_mib: 65536, available_ram_mib: 48000, total_vram_mib: 24576, free_vram_mib: 23000 };
        assert_eq!(defaults().adaptive(m, false), defaults());
        let manual = LaunchSettings { layers: 0, ctx: 2048, ubatch: Some(64), batch: Some(128) };
        assert_eq!(manual.adaptive(laptop(2300), false), manual);
    }

    #[test]
    fn ram_pressure_does_not_move_weights_off_a_roomy_gpu() {
        let m = MemoryInfo { total_ram_mib: 16384, available_ram_mib: 1900, total_vram_mib: 24576, free_vram_mib: 22000 };
        let selected = defaults().adaptive(m, false);
        assert_eq!(selected.layers, -1);
        assert_eq!(selected.ctx, 8192);
        assert_eq!(selected.ubatch, Some(256));
    }

    #[test]
    fn reports_bounded_retries_including_vision_without_cpu_when_ram_is_low() {
        for vision in [false, true] {
            let m = laptop(804);
            let first = defaults().adaptive(m, vision);
            let smaller = first.next(m, vision, OOM).unwrap();
            assert_eq!(smaller.layers, first.layers);
            assert!(smaller.ctx < first.ctx);
            let mid = smaller.next(m, vision, OOM).unwrap();
            assert_eq!(mid.layers, 16);
            let low = mid.next(m, vision, OOM).unwrap();
            assert_eq!(low.layers, 8);
            assert_eq!(low.next(m, vision, OOM), None);
        }
    }

    #[test]
    fn cpu_retry_when_ram_is_available_then_stop() {
        let m = laptop(11000);
        let low = LaunchSettings { layers: 8, ctx: 4096, ubatch: Some(128), batch: Some(256) };
        let cpu = low.next(m, false, OOM).unwrap();
        assert_eq!(cpu.layers, 0);
        assert_eq!(cpu.next(m, false, OOM), None);
    }

    #[test]
    fn unrelated_and_host_errors_do_not_move_weights_to_ram() {
        for msg in ["bad GGUF", "failed to load model", "address in use"] {
            assert_eq!(defaults().next(laptop(1000), false, msg), None);
        }
        let first = defaults().adaptive(laptop(1000), false);
        let reduced = first.next(laptop(1000), false, "std::bad_alloc").unwrap();
        assert_eq!(reduced.layers, first.layers);
        assert_eq!(reduced.next(laptop(1000), false, "std::bad_alloc"), None);
    }
}
