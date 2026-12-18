//! Command-line interface matching core/spec/cli.md.

use std::io::{self, BufRead, Read, Write};
use std::time::Instant;

use num_bigint::BigUint;

use crate::profile::Profile;
use crate::{factor_with_profile, QspError};

pub const EXIT_OK: i32 = 0;
pub const EXIT_FAILED: i32 = 1;
pub const EXIT_INVALID: i32 = 2;

pub const VERSION_STR: &str = env!("QSP_RUSTC_VERSION");

fn escape_json_str(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

/// Parse a decimal integer string matching ^-?[0-9]+$ after trimming whitespace.
/// Rejects negative numbers and values < 2 via QspError::InvalidInput.
pub fn parse_n(raw: &str) -> Result<BigUint, QspError> {
    let text = raw.trim();
    if text.is_empty() || !text.is_ascii() {
        return Err(QspError::InvalidInput(format!(
            "not a decimal integer: {:?}",
            text
        )));
    }
    let (neg, digits) = if let Some(rest) = text.strip_prefix('-') {
        (true, rest)
    } else {
        (false, text)
    };
    if digits.is_empty() || !digits.bytes().all(|b| b.is_ascii_digit()) {
        return Err(QspError::InvalidInput(format!(
            "not a decimal integer: {:?}",
            text
        )));
    }
    if neg {
        return Err(QspError::InvalidInput(format!(
            "N must be an integer >= 2, got {}",
            text
        )));
    }
    BigUint::parse_bytes(digits.as_bytes(), 10)
        .ok_or_else(|| QspError::InvalidInput(format!("not a decimal integer: {:?}", text)))
}

/// Factor one raw input string and return (JSON line, exit code).
pub fn solve_json(raw: &str) -> (String, i32) {
    let mut prof = Profile::new();
    let start = Instant::now();
    let n = match parse_n(raw) {
        Ok(val) => val,
        Err(err) => {
            let json = format!(
                "{{\"n\": {}, \"status\": \"invalid\", \"error\": {}}}",
                escape_json_str(raw.trim()),
                escape_json_str(&err.to_string())
            );
            return (json, EXIT_INVALID);
        }
    };

    match factor_with_profile(&n, &mut prof) {
        Ok(res) => {
            let elapsed_ms = ((start.elapsed().as_secs_f64() * 1000.0) * 1_000_000.0).round() / 1_000_000.0;
            let status = if res.is_trivial() { "prime" } else { "factored" };
            let (g_ms, fb_ms, s_ms, gf2_ms, ex_ms) = prof.stage_ms_tuple();
            let json = format!(
                "{{\"n\": \"{}\", \"status\": \"{}\", \"p\": \"{}\", \"q\": \"{}\", \"elapsed_ms\": {}, \"stats\": {{\"stage_ms\": {{\"guards\": {}, \"factor_base\": {}, \"sieve\": {}, \"gf2\": {}, \"extract\": {}}}, \"counters\": {{\"B\": {}, \"fb_size\": {}, \"relations\": {}, \"deps_tried\": {}, \"partial_relations\": {}, \"combined_relations\": {}, \"polys\": {}}}}}}}",
                res.n,
                status,
                res.p,
                res.q,
                elapsed_ms,
                g_ms,
                fb_ms,
                s_ms,
                gf2_ms,
                ex_ms,
                prof.bound,
                prof.fb_size,
                prof.relations,
                prof.deps_tried,
                prof.partial_relations,
                prof.combined_relations,
                prof.polys
            );
            (json, EXIT_OK)
        }
        Err(QspError::InvalidInput(msg)) => {
            let json = format!(
                "{{\"n\": {}, \"status\": \"invalid\", \"error\": {}}}",
                escape_json_str(raw.trim()),
                escape_json_str(&msg)
            );
            (json, EXIT_INVALID)
        }
        Err(QspError::FactorizationFailed(msg)) => {
            let json = format!(
                "{{\"n\": \"{}\", \"status\": \"failed\", \"error\": {}}}",
                n,
                escape_json_str(&msg)
            );
            (json, EXIT_FAILED)
        }
    }
}

pub fn run_batch<R: BufRead, W: Write>(reader: R, mut writer: W) -> i32 {
    for line in reader.lines() {
        let line = match line {
            Ok(l) => l,
            Err(_) => break,
        };
        if line.trim().is_empty() {
            continue;
        }
        let (json, _) = solve_json(&line);
        let _ = writeln!(writer, "{}", json);
        let _ = writer.flush();
    }
    EXIT_OK
}

pub fn main_with_args(args: &[String]) -> i32 {
    if args.len() == 1 && (args[0] == "--version" || args[0] == "-V") {
        println!("{}", VERSION_STR);
        return EXIT_OK;
    }
    if args.len() == 1 && args[0] == "--batch" {
        let stdin = io::stdin();
        let stdout = io::stdout();
        return run_batch(stdin.lock(), stdout.lock());
    }
    if args.len() > 1 {
        eprintln!("usage: qsp-cli [N | --batch | --version]   (reads N from stdin when omitted)");
        return EXIT_INVALID;
    }
    let raw = if args.len() == 1 {
        args[0].clone()
    } else {
        let mut buf = String::new();
        let _ = io::stdin().read_to_string(&mut buf);
        buf
    };
    let (json, code) = solve_json(&raw);
    println!("{}", json);
    code
}
