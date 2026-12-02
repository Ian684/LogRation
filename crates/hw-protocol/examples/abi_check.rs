use logration_hw_protocol::{Input, Job, Output};
use std::error::Error;
use std::io::{self, BufRead};

fn bytes(hex: &str) -> Result<Vec<u8>, Box<dyn Error>> {
    if !hex.len().is_multiple_of(2) || !hex.is_ascii() {
        return Err("invalid hex".into());
    }
    (0..hex.len())
        .step_by(2)
        .map(|i| Ok(u8::from_str_radix(&hex[i..i + 2], 16)?))
        .collect()
}

fn hex(wire: &[u8]) -> String {
    wire.iter().map(|part| format!("{part:02x}")).collect()
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [p, g, k, w, active] = args.as_slice() else {
        return Err("expected P G K W ACTIVE_MASK".into());
    };
    let config = Job {
        policies: p.parse()?,
        groups: g.parse()?,
        k: k.parse()?,
        window_ms: w.parse()?,
        active: active.parse()?,
    };
    let mut input = Vec::new();
    for line in io::stdin().lock().lines() {
        let line = line?;
        if let Some(output) = line.strip_prefix("output ") {
            println!(
                "roundtrip-output {}",
                hex(&Output::unpack(&bytes(output)?)?.pack())
            );
        } else {
            let event = Input::unpack(&bytes(&line)?)?;
            println!("roundtrip-input {}", hex(&event.pack()));
            input.push(event);
        }
    }
    let job = config.prepare(&input)?;
    let expected = job.scalar();
    let optimized = job.optimized();
    if expected != optimized || expected != job.shared() {
        return Err("CPU mask implementations disagree".into());
    }
    for answer in optimized {
        println!("result {}", hex(&answer.pack()));
    }
    Ok(())
}
