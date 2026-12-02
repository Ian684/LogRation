use logration_hw_protocol::{Input, Job, Output, Prepared};
use std::{error::Error, time::Instant};

type Kernel = fn(&Prepared<'_>) -> Vec<Output>;

fn run(tiles: &[Prepared<'_>], count: usize, kernel: Kernel) -> Vec<u128> {
    let mut result = vec![0; count];
    for (tile, input) in tiles.iter().enumerate() {
        let first = tile * 31 + 1;
        for (answer, part) in result.iter_mut().zip(kernel(input)) {
            *answer |= u128::from(part.mask & 1) | (u128::from(part.mask >> 1) << first);
        }
    }
    result
}

fn next(state: &mut u64) -> u64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    *state
}

fn main() -> Result<(), Box<dyn Error>> {
    let variants: [(&str, Kernel); 3] = [
        ("cpu_scalar", |job| job.scalar()),
        ("cpu_shared", |job| job.shared()),
        ("cpu_optimized", |job| job.optimized()),
    ];
    println!(
        "workload,events,groups,policies,k,w_ms,seed,iteration,backend,threads,elapsed_ns,alerts,mismatch,passes,prep_ns"
    );
    for count in [10_000, 100_000, 1_000_000] {
        for policies in [1usize, 8, 16, 32, 64, 128] {
            let seed = 242024;
            let mut state = seed;
            let begin = Instant::now();
            let tile_count = (policies - 1).div_ceil(31).max(1);
            let widths: Vec<_> = (0..tile_count)
                .map(|tile| (policies - 1 - tile * 31).min(31) + 1)
                .collect();
            let mut inputs: Vec<Vec<_>> =
                widths.iter().map(|_| Vec::with_capacity(count)).collect();
            for row in 0..count {
                let group = (next(&mut state) % 64) as u32;
                let wide = u128::from(next(&mut state)) | (u128::from(next(&mut state)) << 64);
                for (tile, input) in inputs.iter_mut().enumerate() {
                    let mask = (wide >> (tile * 31 + 1)) as u32;
                    let active = u32::MAX >> (32 - widths[tile]);
                    input.push(Input {
                        event_id: row as u64 + 1,
                        timestamp: row as u64 / 3,
                        group,
                        base_match: row % 3 == 0,
                        mask: ((mask << 1) | 1) & active,
                    });
                }
            }
            let jobs = inputs
                .iter()
                .zip(widths)
                .map(|(input, width)| {
                    Job {
                        policies: width as u8,
                        groups: 64,
                        k: 8,
                        window_ms: 1000,
                        active: u32::MAX >> (32 - width),
                    }
                    .prepare(input)
                })
                .collect::<Result<Vec<_>, _>>()?;
            let prep_ns = begin.elapsed().as_nanos();
            let expected = run(&jobs, count, |job| job.scalar());
            let alerts: u64 = expected
                .iter()
                .map(|mask| u64::from(mask.count_ones()))
                .sum();
            for repetition in 0..33 {
                for mode in 0..3 {
                    let (name, kernel) = variants[(repetition + mode) % 3];
                    let start = Instant::now();
                    let actual = run(&jobs, count, kernel);
                    let elapsed = start.elapsed().as_nanos();
                    if actual != expected {
                        return Err(
                            format!("tiled kernel mismatch at {count}/{policies}/{name}").into(),
                        );
                    }
                    if repetition >= 3 {
                        println!(
                            "synthetic_tiled,{count},64,{policies},8,1000,{seed},{},{name},1,{elapsed},{alerts},0,{tile_count},{prep_ns}",
                            repetition - 3
                        );
                    }
                }
            }
        }
    }
    Ok(())
}
