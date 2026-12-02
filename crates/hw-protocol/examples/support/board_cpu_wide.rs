use crate::{KERNELS, decode};
use logration_hw_protocol::{Job, Output};
use std::{error::Error, fs, hint::black_box, time::Instant};

struct Tile<'a> {
    first: u8,
    job: Job,
    input: &'a str,
    expected: &'a str,
}

fn verify(outputs: &[Output], expected: &[u8]) -> Result<(), Box<dyn Error>> {
    if outputs
        .iter()
        .copied()
        .flat_map(Output::pack)
        .eq(expected.iter().copied())
    {
        Ok(())
    } else {
        Err("CPU tile output differs from the reference".into())
    }
}

pub fn run(args: &[String]) -> Result<(), Box<dyn Error>> {
    let [groups, k, window, trial, specs @ ..] = args else {
        return Err("wide benchmark needs G K W TRIAL and tile quadruples".into());
    };
    let groups = groups.parse()?;
    let k = k.parse()?;
    let window_ms = window.parse()?;
    let trial: usize = trial.parse()?;
    if trial >= 33 || specs.len() != 20 {
        return Err("expected a valid trial and five physical policy tiles".into());
    }
    let mut tiles = Vec::with_capacity(5);
    let mut next_first = 1;
    for spec in specs.as_chunks::<4>().0 {
        let first: u8 = spec[0].parse()?;
        let count: u8 = spec[1].parse()?;
        if first != next_first || count != (128 - first).min(31) {
            return Err("tile plan does not cover policies 1 through 127".into());
        }
        let policies = count + 1;
        tiles.push(Tile {
            first,
            job: Job {
                policies,
                groups,
                k,
                window_ms,
                active: u32::MAX >> (32 - policies),
            },
            input: &spec[2],
            expected: &spec[3],
        });
        next_first += count;
    }
    if next_first != 128 {
        return Err("wide tile plan is incomplete".into());
    }
    println!("iteration,backend,boundary,events,policies,threads,elapsed_ns");
    for offset in 0..KERNELS.len() {
        let (backend, replay) = KERNELS[(trial + offset) % KERNELS.len()];
        let mut kernel_ns = 0;
        let mut wire_ns = 0;
        let mut merged = Vec::new();
        for tile in &tiles {
            let wire = fs::read(tile.input)?;
            let expected = fs::read(tile.expected)?;
            {
                let decoded = decode(&wire)?;
                let prepared = tile.job.prepare(&decoded)?;
                let start = Instant::now();
                let output = replay(black_box(&prepared));
                kernel_ns += start.elapsed().as_nanos();
                verify(&output, &expected)?;
            }
            let start = Instant::now();
            let decoded = decode(&wire)?;
            let output = replay(&tile.job.prepare(&decoded)?);
            if tile.first == 1 {
                merged.resize(output.len(), 0);
            }
            if output.len() != merged.len() {
                return Err("policy tiles disagree on event count".into());
            }
            for (total, row) in merged.iter_mut().zip(&output) {
                let baseline = u128::from(row.mask & 1);
                if tile.first != 1 && (*total & 1) != baseline {
                    return Err("CPU tile baseline differs across passes".into());
                }
                *total |= baseline | (u128::from(row.mask >> 1) << tile.first);
            }
            wire_ns += start.elapsed().as_nanos();
            verify(&output, &expected)?;
        }
        for (boundary, elapsed) in [("kernel", kernel_ns), ("prepared_wire", wire_ns)] {
            println!(
                "{trial},{backend},{boundary},{},128,1,{elapsed}",
                merged.len()
            );
        }
    }
    Ok(())
}
