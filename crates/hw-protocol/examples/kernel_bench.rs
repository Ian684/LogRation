use logration_hw_protocol::{Input, Job};
use std::error::Error;
use std::time::Instant;

fn rng(state: &mut u64) -> u64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    *state
}

fn main() -> Result<(), Box<dyn Error>> {
    println!(
        "workload,events,groups,policies,k,w_ms,seed,iteration,backend,threads,elapsed_ns,alerts,mismatch"
    );
    for count in [10_000, 100_000] {
        for policies in [1, 8, 16, 32] {
            let active = (u32::MAX >> (32 - policies)) as u32;
            let seed = 242024;
            let mut state = seed;
            let input: Vec<_> = (0..count)
                .map(|id| Input {
                    event_id: id + 1,
                    timestamp: id / 3,
                    group: (rng(&mut state) % 64) as u32,
                    base_match: id % 3 == 0,
                    mask: (rng(&mut state) as u32 & active) | 1,
                })
                .collect();
            let job = Job {
                policies,
                groups: 64,
                k: 8,
                window_ms: 1000,
                active,
            }
            .prepare(&input)?;
            let expected = job.scalar();
            let true_bits: u32 = expected.iter().map(|item| item.mask.count_ones()).sum();
            for repetition in 0..33 {
                for offset in 0..3 {
                    let mode = (repetition + offset) % 3;
                    let begin = Instant::now();
                    let (actual, name) = match mode {
                        0 => (job.scalar(), "cpu_scalar"),
                        1 => (job.shared(), "cpu_shared"),
                        _ => (job.optimized(), "cpu_optimized"),
                    };
                    let duration = begin.elapsed().as_nanos();
                    if actual != expected {
                        return Err(
                            format!("per-event mismatch at {count}/{policies}/{mode}").into()
                        );
                    }
                    if repetition >= 3 {
                        println!(
                            "synthetic_prepared,{count},64,{policies},8,1000,{seed},{},{name},1,{duration},{true_bits},0",
                            repetition - 3
                        );
                    }
                }
            }
        }
    }
    Ok(())
}
