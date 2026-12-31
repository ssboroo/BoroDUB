//! Dedicated, bounded CPU machine translation using the checked Argos Mongolian v2 worker.
use crate::analyze::{AnalyzePaths, Progress};
use dub_core::Project;
use serde_json::json;
use std::{fs, process::Stdio, thread, time::{Duration, Instant}};

pub(crate) fn translate_project(paths: &AnalyzePaths, proj: &mut Project, src: &str, progress: &Progress) -> Result<(), String> {
    let target = proj.tgt_lang.to_ascii_lowercase();
    let lines: Vec<&str> = proj.segments.iter().map(|s| s.src_text.as_str()).collect();
    let glossary = dub_core::glossary::for_translation(&proj.glossary, &target);
    let rows = translate_rows(&paths.repo_root, &paths.models_root, &paths.work_dir, src, &target, &lines, &glossary, progress)?;
    for (s, translated) in proj.segments.iter_mut().zip(rows) { s.tgt_text = translated; }
    proj.meta.extra.insert("src_lang".into(), json!(src.to_ascii_lowercase()));
    Ok(())
}

/// The editor can call the same worker without rebuilding or re-recognizing the project.
pub(crate) fn translate_rows(
    repo_root: &std::path::Path, models_root: &std::path::Path, work_dir: &std::path::Path,
    src: &str, tgt: &str, lines: &[&str], glossary: &[dub_core::GlossaryEntry], progress: &Progress,
) -> Result<Vec<String>, String> {
    let source = src.to_ascii_lowercase();
    let target = tgt.to_ascii_lowercase();
    if source == target && matches!(target.as_str(), "en" | "mn") {
        return Ok(lines.iter().map(|s| s.to_string()).collect());
    }
    if lines.is_empty() { return Ok(Vec::new()); }
    if !matches!((source.as_str(), target.as_str()), ("en", "mn") | ("mn", "en")) {
        return Err("Argos Mongolian: эх хэлээ Англи (en) эсвэл Монгол (mn) гэж сонгоно уу. Бусад хэлэнд ерөнхий орчуулгын загвар сонгоно.".into());
    }
    crate::llm_provider::release_local_models();
    crate::acpp::stop();
    let model = crate::models::argos_model_dir(models_root);
    let archive = model.join(format!("{source}-{target}-fp16.argosmodel"));
    let download = !archive.is_file();
    if download {
        progress(json!({"type":"progress","stage":"download","msg":format!("Argos Mongolian v2 · {source} → {target} · model download")}));
    }
    let runtime = repo_root.join("tools/madlad");
    let python = runtime.join("python.exe");
    let worker = runtime.join("argos_worker.py");
    if !python.is_file() || !worker.is_file() {
        return Err("Argos CPU runtime missing: install the complete RainyDUB installer.".into());
    }
    let tmp = tempfile::tempdir_in(work_dir).map_err(|e| e.to_string())?;
    let input = tmp.path().join("input.json");
    let output = tmp.path().join("output.json");
    let errlog = tmp.path().join("error.log");
    let progress_dir = tmp.path().join("progress");
    fs::create_dir(&progress_dir).map_err(|e| e.to_string())?;
    fs::write(&input, serde_json::to_vec(&json!({"source":source, "target":target, "lines":lines})).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    crate::jobs::check_cancelled()?;
    if !download { progress(json!({"type":"progress","stage":"translate","msg":"Argos Mongolian v2 · CPU"})); }
    let mut command = dub_core::proc::host_command(&python);
    command.arg("-I").arg(&worker);
    if download { command.arg("--allow-download"); }
    let mut child = command.arg("--model").arg(&model).arg("--input").arg(&input).arg("--output").arg(&output).arg("--progress-dir").arg(&progress_dir)
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::from(fs::File::create(&errlog).map_err(|e| e.to_string())?))
        .spawn().map_err(|e| format!("Argos: {e}"))?;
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
                        progress(json!({"type":"progress","stage":"translate","msg":format!("Argos · {done}/{total}"),"pct":100.0 * done as f64 / total as f64}));
                    }
                }
            }
        }
        if let Err(e) = crate::jobs::check_cancelled() {
            let _ = child.kill(); let _ = child.wait(); return Err(e);
        }
        if start.elapsed() > Duration::from_secs(7200) {
            let _ = child.kill(); let _ = child.wait(); return Err("Argos: translation timeout".into());
        }
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(status)) => {
                let log = fs::read_to_string(&errlog).unwrap_or_default();
                let tail: String = log.chars().rev().take(1800).collect::<Vec<_>>().into_iter().rev().collect();
                return Err(format!("Argos: {status}: {tail}"));
            }
            Ok(None) => thread::sleep(Duration::from_millis(200)),
            Err(e) => { let _ = child.kill(); let _ = child.wait(); return Err(e.to_string()); }
        }
    }
    let rows: Vec<String> = serde_json::from_slice(&fs::read(output).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    if rows.len()!=lines.len() { return Err("Argos: invalid output count".into()); }
    let mut untranslated = 0;
    let mut nonempty = 0;
    for (source_text, translated) in lines.iter().zip(&rows) {
        if !source_text.trim().is_empty() {
            nonempty += 1;
            if translated.trim().is_empty() { return Err("Argos: empty translation".into()); }
            if dub_translate::looks_untranslated(source_text, translated, &target, glossary) { untranslated += 1; }
        }
    }
    if untranslated > 0 { return Err(format!("Argos: {untranslated}/{nonempty} untranslated segments; review the source language")); }
    if nonempty > 0 {
        progress(json!({"type":"progress","stage":"translate","msg":format!("Argos · {}/{}", nonempty - untranslated, nonempty),"pct":100.0}));
    }
    Ok(rows)
}

pub(crate) fn editor_rows(
    repo: &std::path::Path, models: &std::path::Path, work: &std::path::Path,
    p: &Project, target: &str, progress: &Progress,
) -> Result<(Vec<String>, Vec<String>), String> {
    let source = p.meta.extra.get("src_lang").and_then(|v| v.as_str()).unwrap_or("auto");
    let glossary = dub_core::glossary::for_translation(&p.glossary, target);
    let mut output = vec![String::new(); p.segments.len()];
    // Manually added lines originate in the previous target language, not in the recorded audio language.
    for manual in [false, true] {
        let group: Vec<(usize, &str)> = p.segments.iter().enumerate()
            .filter(|(_, s)| s.src_text.trim().is_empty() == manual)
            .map(|(i, s)| (i, if manual { s.tgt_text.as_str() } else { s.src_text.as_str() })).collect();
        let lines: Vec<&str> = group.iter().map(|(_, text)| *text).collect();
        let lang = if manual { p.tgt_lang.as_str() } else { source };
        let rows = translate_rows(repo, models, work, lang, target, &lines, &glossary, progress)?;
        for ((i, _), translated) in group.into_iter().zip(rows) { output[i] = translated; }
    }
    let titles: Vec<&str> = p.captions.titles.iter().map(|t| t.text.as_str()).collect();
    let title_rows = translate_rows(repo, models, work, source, target, &titles, &[], progress)?;
    Ok((output, title_rows))
}
