use ring::{digest, signature};
use std::{fs, path::Path};
use winreg::{enums::{HKEY_LOCAL_MACHINE, KEY_READ, KEY_WOW64_64KEY}, RegKey};

const LEGACY_PUBLIC: [u8; 32] = [0x80,0xa8,0x52,0x71,0x01,0xc4,0xe8,0xed,0xc5,0x5a,0x94,0xa5,0x9f,0x46,0xed,0x7d,0x33,0x9f,0x69,0xc1,0x3e,0xf5,0x6d,0xf5,0x57,0x2b,0x13,0x62,0xef,0x3b,0x6e,0x56];
const ADMIN_PUBLIC: [u8; 32] = [0x1c,0xec,0xd4,0x65,0x65,0x74,0xdf,0xe7,0xa1,0xa6,0x2f,0x23,0x3a,0xac,0x78,0xf4,0xae,0xdf,0x89,0x3e,0x00,0xd6,0xbf,0x40,0xe7,0x2a,0xb0,0x6b,0x5a,0x82,0x1d,0x93];
const DEVICE_ERROR: &str = "Компьютерийн дугаарыг уншиж чадсангүй.";
const INVALID: &str = "Лиценз энэ компьютерт тохирохгүй эсвэл файл гэмтсэн байна.";

fn read(path: &Path, device: &str) -> Option<Vec<u8>> {
    if fs::metadata(path).ok()?.len() != 64 { return None; }
    let bytes = fs::read(path).ok()?;
    let message = format!("rainydub:1:{device}");
    if ![LEGACY_PUBLIC, ADMIN_PUBLIC].iter().any(|key| {
        signature::UnparsedPublicKey::new(&signature::ED25519, key)
            .verify(message.as_bytes(), &bytes).is_ok()
    }) { return None; }
    Some(bytes)
}

pub fn verify() -> Result<(), &'static str> {
    let guid: String = RegKey::predef(HKEY_LOCAL_MACHINE)
        .open_subkey_with_flags(r"SOFTWARE\Microsoft\Cryptography", KEY_READ | KEY_WOW64_64KEY)
        .and_then(|k| k.get_value("MachineGuid")).map_err(|_| DEVICE_ERROR)?;
    if guid.trim().len() < 32 { return Err(DEVICE_ERROR); }
    let id = digest::digest(&digest::SHA256, format!("rainydub:windows:{}",guid.trim().to_ascii_lowercase()).as_bytes());
    let device = id.as_ref().iter().map(|b| format!("{b:02x}")).collect::<String>();
    let dest = std::env::current_exe().map_err(|_| DEVICE_ERROR)?.with_file_name("RainyDUB.lic");
    if read(&dest, &device).is_some() { return Ok(()); }
    if let Some(old)=std::env::var_os("LOCALAPPDATA").map(|d|std::path::PathBuf::from(d).join("Programs/RainyDUB/RainyDUB.lic")){
        if let Some(bytes)=read(&old,&device){if fs::write(&dest,bytes).is_ok(){return Ok(());}}
    }
    let ask = rfd::MessageDialog::new().set_title("RainyDUB · Лиценз")
        .set_description(format!("Компьютерийн код\n{device}\n\nИдэвхжүүлэх хуудас нээгдэнэ. Лицензтэй бол RainyDUB.lic файлаа сонгоно уу."))
        .set_buttons(rfd::MessageButtons::OkCancel).show();
    if ask != rfd::MessageDialogResult::Ok { return Err("Идэвхжүүлэлтийг цуцаллаа."); }
    let url = format!("https://dub.rainy.studio/activate/#{device}");
    dub_core::proc::host_command("explorer.exe").arg(url).spawn().map_err(|_| "Хөтөч нээж чадсангүй.")?;
    let path = rfd::FileDialog::new().set_title("Татсан RainyDUB.lic файлыг сонгоно уу")
        .add_filter("RainyDUB", &["lic"]).pick_file().ok_or(INVALID)?;
    let data = read(&path, &device).ok_or(INVALID)?;
    fs::write(dest, data).map_err(|_| "Лиценз хадгалах эрхийг шалгана уу.")
}
