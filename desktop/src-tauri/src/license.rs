use ring::{digest, signature};
use std::{fs, path::Path};
use winreg::{enums::{HKEY_LOCAL_MACHINE, KEY_READ, KEY_WOW64_64KEY}, RegKey};

const PUBLIC: [u8; 32] = [0x80,0xa8,0x52,0x71,0x01,0xc4,0xe8,0xed,0xc5,0x5a,0x94,0xa5,0x9f,0x46,0xed,0x7d,0x33,0x9f,0x69,0xc1,0x3e,0xf5,0x6d,0xf5,0x57,0x2b,0x13,0x62,0xef,0x3b,0x6e,0x56];
const DEVICE_ERROR: &str = "Компьютерийн дугаарыг уншиж чадсангүй.";
const INVALID: &str = "Лиценз энэ компьютерт тохирохгүй эсвэл файл гэмтсэн байна.";

fn read(path: &Path, device: &str) -> Option<Vec<u8>> {
    if fs::metadata(path).ok()?.len() != 64 { return None; }
    let bytes = fs::read(path).ok()?;
    let message = format!("rainydub:1:{device}");
    signature::UnparsedPublicKey::new(&signature::ED25519, PUBLIC)
        .verify(message.as_bytes(), &bytes).ok()?;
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
    let ask = rfd::MessageDialog::new().set_title("RainyDUB · Лиценз")
        .set_description("Төлбөр хийсэн хөтөч дээр компьютерийн кодыг баталгаажуулж, татсан RainyDUB.lic файлаа сонгоно уу. Сайт руу зөвхөн Windows дугаарын хэш дамжина.")
        .set_buttons(rfd::MessageButtons::OkCancel).show();
    if ask != rfd::MessageDialogResult::Ok { return Err("Идэвхжүүлэлтийг цуцаллаа."); }
    let url = format!("https://rainydub-mn.boroo-boldkh-6447.chatgpt.site/#activate={device}");
    dub_core::proc::host_command("explorer.exe").arg(url).spawn().map_err(|_| "Хөтөч нээж чадсангүй.")?;
    let path = rfd::FileDialog::new().set_title("Татсан RainyDUB.lic файлыг сонгоно уу")
        .add_filter("RainyDUB", &["lic"]).pick_file().ok_or(INVALID)?;
    let data = read(&path, &device).ok_or(INVALID)?;
    fs::write(dest, data).map_err(|_| "Лиценз хадгалах эрхийг шалгана уу.")
}
