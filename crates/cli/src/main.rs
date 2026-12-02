use clap::{Parser, Subcommand};
use logration_ingest::{Limits, normalize};
use logration_ir::canonical;
use serde_json::json;
use std::error::Error;
use std::fs::{File, OpenOptions};
use std::io::{self, BufWriter, Write};
use std::path::PathBuf;
use std::process::ExitCode;

#[derive(Parser)]
#[command(version, about = "Audit historical security telemetry and normalize datasets offline")]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Check source hashes, parse records and report errors.
    Validate { manifest: PathBuf },
    /// Write normalized JSONL into a new file.
    Normalize {
        manifest: PathBuf,
        #[arg(long)]
        out: PathBuf,
        #[arg(long)]
        allow_rejected: bool,
        #[arg(long, default_value_t = 1_048_576)]
        max_record_bytes: usize,
        #[arg(long, default_value_t = 250_000)]
        max_events: usize,
    },
    /// Print counts, provenance and byte boundaries.
    Inspect { manifest: PathBuf },
}

fn run() -> Result<ExitCode, Box<dyn Error>> {
    let (manifest, out, allow_rejected, limits) = match Cli::parse().command {
        Command::Validate { manifest } | Command::Inspect { manifest } => (manifest, None, false, Limits::default()),
        Command::Normalize { manifest, out, allow_rejected, max_record_bytes, max_events } => {
            (manifest, Some(out), allow_rejected, Limits { max_record_bytes, max_events })
        }
    };
    let normalized = normalize(&manifest, limits)?;
    let rejected = normalized.report.rejected != 0;
    let report = json!({
        "schema_version": 1, "manifest_sha256": normalized.manifest_sha256,
        "complete": !rejected, "stats": normalized.report, "quarantine": normalized.quarantine,
    });
    let mut stdout = io::stdout().lock();
    serde_json::to_writer_pretty(&mut stdout, &report)?;
    writeln!(stdout)?;
    if rejected && !allow_rejected {
        return Ok(ExitCode::from(2));
    }
    if let Some(out) = out {
        let file: File = OpenOptions::new().write(true).create_new(true).open(out)?;
        let mut writer = BufWriter::new(file);
        for event in normalized.events {
            writer.write_all(&canonical(&event)?)?;
            writer.write_all(b"\n")?;
        }
        writer.flush()?;
    }
    Ok(ExitCode::SUCCESS)
}

fn main() -> ExitCode {
    match run() {
        Ok(code) => code,
        Err(error) => {
            eprintln!("logration: {error}");
            ExitCode::FAILURE
        }
    }
}
