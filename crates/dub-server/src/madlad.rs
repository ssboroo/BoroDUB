//! Dedicated, bounded CPU machine translation. Never pass CT2 weights to llama.cpp.
use crate::analyze::{AnalyzePaths, Progress};
use dub_core::Project;
use serde_json::json;
use std::{fs, process::Stdio, thread, time::{Duration, Instant}};

pub(crate) fn translate_project(paths: &AnalyzePaths, proj: &mut Project, src: &str, progress: &Progress) -> Result<(), String> {
    let source = src.to_ascii_lowercase();
    let target = proj.tgt_lang.to_ascii_lowercase();
    if !matches!((source.as_str(), target.as_str()), ("en", "mn") | ("mn", "en")) {
        return Err("MADLAD Mongolian: эх хэлээ Англи (en) эсвэл Монгол (mn) гэж сонгоно уу. Бусад хэлэнд ерөнхий орчуулгын загвар сонгоно.".into());
    }
    crate::llm_provider::release_local_models();
    crate::acpp::stop();
    let model = crate::models::madlad_model_dir(&paths.models_root);
    let files = [("model.bin", 2949874500_u64), ("config.json",224), ("shared_vocabulary.json",5477099), ("tokenizer.json",16629562), ("tokenizer_config.json",371)];
    if files.iter().any(|(name,size)| fs::metadata(model.join(name)).map_or(true, |m| m.len()!=*size)) {
        let ctl = crate::jobs::current();
        let cancel = || ctl.as_ref().is_some_and(|c| c.is_cancelled());
        crate::setup::download_components(&paths.repo_root, &["madlad-mn".into()], &cancel, &|event| progress(event)).map_err(|e| e.detail)?;
    }
    let runtime = paths.repo_root.join("tools/madlad");
    let python = runtime.join("python.exe");
    let worker = runtime.join("madlad_worker.py");
    if !python.is_file() || !worker.is_file() {
        return Err("MADLAD CPU runtime missing: install the complete RainyDUB installer.".into());
    }
    let tmp = tempfile::tempdir_in(&paths.work_dir).map_err(|e| e.to_string())?;
    let input = tmp.path().join("input.json");
    let output = tmp.path().join("output.json");
    let errlog = tmp.path().join("error.log");
    let progress_dir = tmp.path().join("progress");
    fs::create_dir(&progress_dir).map_err(|e| e.to_string())?;
    let lines: Vec<&str> = proj.segments.iter().map(|s| s.src_text.as_str()).collect();
    fs::write(&input, serde_json::to_vec(&json!({"source":source, "target":target, "lines":lines})).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    crate::jobs::check_cancelled()?;
    progress(json!({"stage":"translate","msg":"MADLAD Mongolian INT8 · CPU"}));
    let mut child = dub_core::proc::host_command(&python)
        .arg("-I").arg(&worker).arg("--model").arg(&model).arg("--input").arg(&input).arg("--output").arg(&output).arg("--progress-dir").arg(&progress_dir)
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::from(fs::File::create(&errlog).map_err(|e| e.to_string())?))
        .spawn().map_err(|e| format!("MADLAD: {e}"))?;
    let start = Instant::now();
    let mut reported: Option<u64> = None;
    loop {
        if let Ok(entries) = fs::read_dir(&progress_dir) {
            let latest = entries.filter_map(Result::ok).map(|e| e.path())
                .filter(|p| p.extension().is_some_and(|ext| ext == "json")).max();
            if let Some(value) = latest.and_then(|p| fs::read(p).ok())
                .and_then(|b| serde_json::from_slice::<serde_json::Value>(&b).ok()) {
                if let (Some(done), Some(total)) = (value["done"].as_u64(), value["total"].as_u64()) {
                    if total > 0 && done <= total && reported.is_none_or(|prev| done > prev) {
                        reported = Some(done);
                        progress(json!({"stage":"translate","msg":format!("MADLAD · {done}/{total}"),"pct":100.0 * done as f64 / total as f64}));
                    }
                }
            }
        }
        if let Err(e) = crate::jobs::check_cancelled() {
            let _ = child.kill(); let _ = child.wait(); return Err(e);
        }
        if start.elapsed() > Duration::from_secs(7200) {
            let _ = child.kill(); let _ = child.wait(); return Err("MADLAD: translation timeout".into());
        }
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(status)) => {
                let log = fs::read_to_string(&errlog).unwrap_or_default();
                let tail: String = log.chars().rev().take(1800).collect::<Vec<_>>().into_iter().rev().collect();
                return Err(format!("MADLAD: {status}: {tail}"));
            }
            Ok(None) => thread::sleep(Duration::from_millis(200)),
            Err(e) => { let _ = child.kill(); let _ = child.wait(); return Err(e.to_string()); }
        }
    }
    let rows: Vec<String> = serde_json::from_slice(&fs::read(output).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    if rows.len()!=proj.segments.len() { return Err("MADLAD: invalid output count".into()); }
    let glossary = dub_core::glossary::for_translation(&proj.glossary, &target);
    let mut untranslated = 0;
    let mut nonempty = 0;
    for (s, translated) in proj.segments.iter().zip(&rows) {
        if !s.src_text.trim().is_empty() {
            nonempty += 1;
            if translated.trim().is_empty() { return Err("MADLAD: empty translation".into()); }
            if dub_translate::looks_untranslated(&s.src_text, translated, &target, &glossary) { untranslated += 1; }
        }
    }
    if nonempty > 0 && untranslated * 2 >= nonempty { return Err("MADLAD: too many untranslated segments".into()); }
    for (s, translated) in proj.segments.iter_mut().zip(rows) { s.tgt_text = translated; }
    if nonempty > 0 {
        progress(json!({"stage":"translate","msg":format!("MADLAD · {}/{}", nonempty - untranslated, nonempty),"pct":100.0}));
    }
    Ok(())
}
