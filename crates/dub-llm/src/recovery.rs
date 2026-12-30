// Only retry failed model placement. Bad files and host RAM errors need different remedies.
pub(crate) fn next_layers(current: i32, stderr: &str) -> Option<i32> {
    let log = stderr.to_ascii_lowercase();
    let cuda_oom = log.contains("cudamalloc failed: out of memory")
        || log.contains("cuda_error_out_of_memory")
        || log.contains("unable to allocate cuda0 buffer")
        || log.contains("failed to allocate cuda0 buffer");
    if !cuda_oom || current == 0 { return None; }
    Some(if current < 0 || current > 8 { 8 } else { 0 })
}

#[cfg(test)]
mod tests {
    use super::next_layers;
    #[test]
    fn reported_cuda_error_has_bounded_retries() {
        let log = "allocating 4323.58 MiB on device 0: cudaMalloc failed: out of memory";
        assert_eq!(next_layers(-1, log), Some(8));
        assert_eq!(next_layers(8, log), Some(0));
        assert_eq!(next_layers(0, log), None);
    }
    #[test]
    fn does_not_raise_a_low_limit() {
        assert_eq!(next_layers(3, "unable to allocate CUDA0 buffer"), Some(0));
    }
    #[test]
    fn does_not_retry_unrelated_failures() {
        for msg in ["bad GGUF", "failed to load model", "CPU out of memory", "address in use"] {
            assert_eq!(next_layers(-1, msg), None);
        }
    }
}
