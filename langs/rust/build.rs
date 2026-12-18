use std::process::Command;

fn main() {
    let rustc = std::env::var("RUSTC").unwrap_or_else(|_| "rustc".to_string());
    let ver = Command::new(rustc)
        .arg("--version")
        .output()
        .ok()
        .and_then(|o| String::from_utf8(o.stdout).ok())
        .map(|s| s.trim().to_string())
        .unwrap_or_else(|| "rustc (unknown)".to_string());
    // "rustc 1.85.1 (hash date) ..." -> "rustc 1.85.1"; build.sh adds an optional variant suffix
    // (QSP_RUST_VARIANT, e.g. "target-cpu=native" / "musl static") so --version names the build.
    let mut parts = ver.split_whitespace();
    let mut short = match (parts.next(), parts.next()) {
        (Some(a), Some(b)) => format!("{} {}", a, b),
        _ => ver.clone(),
    };
    if let Ok(suffix) = std::env::var("QSP_RUST_VARIANT") {
        if !suffix.trim().is_empty() {
            short = format!("{} ({})", short, suffix.trim());
        }
    }
    println!("cargo:rustc-env=QSP_RUSTC_VERSION={}", short);
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-env-changed=QSP_RUST_VARIANT");
}
