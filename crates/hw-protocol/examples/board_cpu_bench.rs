//! Time CPU implementations against the exact wire inputs used by the board.

use logration_hw_protocol::{INPUT_BYTES, Input, Job, Output, Prepared};
use std::{error::Error, fs, hint::black_box, time::Instant};

#[path = "support/board_cpu_wide.rs"]
mod wide;

type Kernel = for<'a> fn(&Prepared<'a>) -> Vec<Output>;
const KERNELS: [(&str, Kernel); 3] = [
    ("cpu_scalar", |job| job.scalar()),
    ("cpu_shared", |job| job.shared()),
    ("cpu_optimized", |job| job.optimized()),
];

fn decode(wire: &[u8]) -> Result<Vec<Input>, Box<dyn Error>> {
    let (frames, remainder) = wire.as_chunks::<INPUT_BYTES>();
    if !remainder.is_empty() {
        return Err("input ends in a partial event".into());
    }
    frames
        .iter()
        .map(|frame| Ok(Input::unpack(frame)?))
        .collect()
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if let [mode, wide_args @ ..] = args.as_slice()
        && mode == "wide"
    {
        return wide::run(wide_args);
    }
    let [
        p,
        g,
        k,
        w,
        active,
        input_file,
        expected_file,
        remaining @ ..,
    ] = args.as_slice()
    else {
        return Err("expected P G K W ACTIVE_MASK input.bin expected.bin [TRIAL]".into());
    };
    let (repetitions, warmups) = match remaining {
        [] => (0..33, 3),
        [trial] => {
            let index: usize = trial.parse()?;
            if index >= 33 {
                return result_error();
            }
            (index..index + 1, 0)
        }
        _ => return result_error(),
    };
    let config = Job {
        policies: p.parse()?,
        groups: g.parse()?,
        k: k.parse()?,
        window_ms: w.parse()?,
        active: active.parse()?,
    };
    let wire = fs::read(input_file)?;
    let expected = fs::read(expected_file)?;
    let input = decode(&wire)?;
    let prepared = config.prepare(&input)?;
    let active_policies = config.active.count_ones();
    println!("iteration,backend,boundary,events,policies,threads,elapsed_ns");
    for repetition in repetitions {
        for offset in 0..KERNELS.len() {
            let (backend, replay) = KERNELS[(repetition + offset) % KERNELS.len()];
            let started = Instant::now();
            let result = replay(black_box(&prepared));
            let kernel_ns = started.elapsed().as_nanos();
            if !result
                .into_iter()
                .flat_map(Output::pack)
                .eq(expected.iter().copied())
            {
                return Err(format!("{backend} kernel output differs from the reference").into());
            }

            let started = Instant::now();
            let decoded = decode(black_box(&wire))?;
            let result = replay(&config.prepare(&decoded)?);
            let output: Vec<_> = result.into_iter().flat_map(Output::pack).collect();
            let wire_ns = started.elapsed().as_nanos();
            if output != expected {
                return Err(format!("{backend} wire output differs from the reference").into());
            }
            if repetition >= warmups {
                for (boundary, elapsed) in [("kernel", kernel_ns), ("prepared_wire", wire_ns)] {
                    println!(
                        "{},{backend},{boundary},{},{active_policies},1,{elapsed}",
                        repetition - warmups,
                        input.len()
                    );
                }
            }
        }
    }
    Ok(())
}

fn result_error() -> Result<(), Box<dyn Error>> {
    Err("expected an optional trial index from 0 through 32".into())
}
