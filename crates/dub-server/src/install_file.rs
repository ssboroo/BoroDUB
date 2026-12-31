//! Replace a verified archive entry safely, including already-loaded Windows DLLs.
use std::{fs, io, path::Path};

#[cfg(not(windows))]
pub(crate) fn replace_staged(staged: &Path, dest: &Path) -> io::Result<()> {
    fs::rename(staged, dest)
}

#[cfg(windows)]
pub(crate) fn replace_staged(staged: &Path, dest: &Path) -> io::Result<()> {
    for attempt in 0..=4 {
        match fs::rename(staged, dest) {
            Ok(()) => return Ok(()),
            Err(err) if matches!(err.raw_os_error(), Some(5 | 32 | 33)) => {
                // Only reuse a locked file if every byte matches the verified archive entry.
                if (attempt == 0 || attempt == 4) && same_contents(staged, dest).unwrap_or(false) {
                    let _ = fs::remove_file(staged);
                    return Ok(());
                }
                if attempt == 4 {
                    return Err(io::Error::new(err.kind(), format!(
                        "Windows denied replacement ({err}). Existing file preserved. Fully close RainyDUB, restart Windows, then resume the project."
                    )));
                }
                std::thread::sleep(std::time::Duration::from_millis(250));
            }
            Err(err) => return Err(err),
        }
    }
    unreachable!("bounded replacement loop")
}

#[cfg(windows)]
fn same_contents(left: &Path, right: &Path) -> io::Result<bool> {
    use std::io::Read;
    let mut a = fs::File::open(left)?;
    let mut b = fs::File::open(right)?;
    let ma = a.metadata()?;
    let mb = b.metadata()?;
    if !ma.is_file() || !mb.is_file() || ma.len() != mb.len() { return Ok(false); }
    let mut remaining = ma.len();
    let mut ab = [0_u8; 65536];
    let mut bb = [0_u8; 65536];
    while remaining > 0 {
        let n = remaining.min(ab.len() as u64) as usize;
        a.read_exact(&mut ab[..n])?;
        b.read_exact(&mut bb[..n])?;
        if ab[..n] != bb[..n] { return Ok(false); }
        remaining -= n as u64;
    }
    Ok(a.read(&mut ab[..1])? == 0 && b.read(&mut bb[..1])? == 0)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{path::PathBuf, sync::atomic::{AtomicU64, Ordering}, time::{SystemTime, UNIX_EPOCH}};
    static NEXT: AtomicU64 = AtomicU64::new(0);
    struct Dir(PathBuf);
    impl Dir {
        fn new() -> Self {
            let p = std::env::temp_dir().join(format!("rainydub-dll-test-{}-{}-{}",
                std::process::id(), SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos(),
                NEXT.fetch_add(1, Ordering::Relaxed)));
            fs::create_dir(&p).unwrap();
            Self(p)
        }
    }
    impl Drop for Dir {
        fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
    }

    #[test]
    fn fresh_install_and_unlocked_upgrade() {
        let d = Dir::new();
        let dest = d.0.join("library.dll");
        let staged = d.0.join("library.dll.part");
        fs::write(&staged, b"old").unwrap();
        replace_staged(&staged, &dest).unwrap();
        assert_eq!(fs::read(&dest).unwrap(), b"old");
        fs::write(&staged, b"new").unwrap();
        replace_staged(&staged, &dest).unwrap();
        assert_eq!(fs::read(&dest).unwrap(), b"new");
        assert!(!staged.exists());
    }

    #[cfg(windows)]
    #[test]
    fn locked_identical_dll_is_reused_without_overwriting() {
        use std::os::windows::fs::OpenOptionsExt;
        let d = Dir::new();
        let dest = d.0.join("cublasLt64_13.dll");
        let staged = d.0.join("cublasLt64_13.dll.part");
        let bytes = vec![17_u8; 150_000];
        fs::write(&dest, &bytes).unwrap();
        fs::write(&staged, &bytes).unwrap();
        let hold = fs::OpenOptions::new().read(true).share_mode(1).open(&dest).unwrap();
        assert!(fs::rename(&staged, &dest).is_err());
        replace_staged(&staged, &dest).unwrap();
        assert_eq!(fs::read(&dest).unwrap(), bytes);
        assert!(!staged.exists());
        drop(hold);
    }

    #[cfg(windows)]
    #[test]
    fn locked_different_dll_is_not_accepted_or_destroyed() {
        use std::os::windows::fs::OpenOptionsExt;
        let d = Dir::new();
        let dest = d.0.join("cublasLt64_13.dll");
        let staged = d.0.join("cublasLt64_13.dll.part");
        fs::write(&dest, b"old").unwrap();
        fs::write(&staged, b"new").unwrap();
        let hold = fs::OpenOptions::new().read(true).share_mode(1).open(&dest).unwrap();
        assert!(replace_staged(&staged, &dest).is_err());
        assert_eq!(fs::read(&dest).unwrap(), b"old");
        assert_eq!(fs::read(&staged).unwrap(), b"new");
        drop(hold);
        replace_staged(&staged, &dest).unwrap();
        assert_eq!(fs::read(&dest).unwrap(), b"new");
    }
}
