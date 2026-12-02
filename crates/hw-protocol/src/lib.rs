use std::collections::{HashSet, VecDeque};
use std::fmt;

pub mod abi;
pub const INPUT_BYTES: usize = (abi::ABI_INPUT_BEATS * abi::ABI_DATA_WIDTH_BITS / 8) as usize;
pub const OUTPUT_BYTES: usize = (abi::ABI_OUTPUT_BEATS * abi::ABI_DATA_WIDTH_BITS / 8) as usize;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Input {
    pub event_id: u64,
    pub timestamp: u64,
    pub group: u32,
    pub base_match: bool,
    pub mask: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Output {
    pub event_id: u64,
    pub mask: u32,
    pub status: u16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    BadLength,
    BadReserved,
    BadGroup,
    BadMask,
    BadTime,
    BadConfiguration,
    BadStatus,
    DuplicateIdentity,
}

impl fmt::Display for Error {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}
impl std::error::Error for Error {}

impl Input {
    pub fn pack(self) -> [u8; INPUT_BYTES] {
        let mut result = [0; INPUT_BYTES];
        result[..8].copy_from_slice(&self.event_id.to_le_bytes());
        result[8..16].copy_from_slice(&self.timestamp.to_le_bytes());
        let descriptor = u64::from(self.group) | (u64::from(self.base_match) << 32);
        result[16..24].copy_from_slice(&descriptor.to_le_bytes());
        result[24..28].copy_from_slice(&self.mask.to_le_bytes());
        result
    }

    pub fn unpack(wire: &[u8]) -> Result<Self, Error> {
        let [id, ts, descriptor, mask] = beats::<4>(wire)?;
        if descriptor >> 33 != 0 || mask >> 32 != 0 {
            return Err(Error::BadReserved);
        }
        Ok(Self {
            event_id: id,
            timestamp: ts,
            group: descriptor as u32,
            base_match: (descriptor >> 32) != 0,
            mask: mask as u32,
        })
    }
}

impl Output {
    pub fn pack(self) -> [u8; OUTPUT_BYTES] {
        let mut result = [0; OUTPUT_BYTES];
        result[..8].copy_from_slice(&self.event_id.to_le_bytes());
        result[8..12].copy_from_slice(&self.mask.to_le_bytes());
        result[12..14].copy_from_slice(&self.status.to_le_bytes());
        result
    }

    pub fn unpack(wire: &[u8]) -> Result<Self, Error> {
        let [event_id, status_mask] = beats::<2>(wire)?;
        if status_mask >> 48 != 0 {
            return Err(Error::BadReserved);
        }
        let status = (status_mask >> 32) as u16;
        if status > 6 {
            return Err(Error::BadStatus);
        }
        Ok(Self {
            event_id,
            mask: status_mask as u32,
            status,
        })
    }
}

fn beats<const N: usize>(wire: &[u8]) -> Result<[u64; N], Error> {
    if wire.len() != N * 8 {
        return Err(Error::BadLength);
    }
    let mut beats = [0; N];
    for (part, slot) in wire.chunks_exact(8).zip(&mut beats) {
        *slot = u64::from_le_bytes(part.try_into().map_err(|_| Error::BadLength)?);
    }
    Ok(beats)
}

pub fn offset(timestamp: i64, origin: i64) -> Result<u64, Error> {
    u64::try_from(i128::from(timestamp) - i128::from(origin)).map_err(|_| Error::BadTime)
}

#[cfg(test)]
mod tests {
    use super::{Error, offset};

    #[test]
    fn relative_timestamp_preserves_entire_signed_domain() {
        assert_eq!(offset(i64::MIN, i64::MIN), Ok(0));
        assert_eq!(offset(i64::MAX, i64::MIN), Ok(u64::MAX));
        assert_eq!(offset(-1, 0), Err(Error::BadTime));
    }
}

#[derive(Clone, Copy)]
pub struct Job {
    pub policies: u8,
    pub groups: u16,
    pub k: u8,
    pub window_ms: u64,
    pub active: u32,
}

impl Job {
    pub fn prepare(self, input: &[Input]) -> Result<Prepared<'_>, Error> {
        if !(1..=32).contains(&self.policies)
            || !(1..=256).contains(&self.groups)
            || !(1..=16).contains(&self.k)
            || self.active & 1 == 0
            || u64::from(self.active) >> self.policies != 0
        {
            return Err(Error::BadConfiguration);
        }
        let mut ids = HashSet::new();
        let mut previous = None;
        for event in input {
            if event.group >= u32::from(self.groups) {
                return Err(Error::BadGroup);
            }
            if event.mask & 1 == 0 || event.mask & !self.active != 0 {
                return Err(Error::BadMask);
            }
            if !ids.insert(event.event_id) {
                return Err(Error::DuplicateIdentity);
            }
            let order = (event.timestamp, event.event_id);
            if previous.is_some_and(|previous| previous > order) {
                return Err(Error::BadTime);
            }
            previous = Some(order);
        }
        Ok(Prepared { job: self, input })
    }
}

pub struct Prepared<'a> {
    job: Job,
    input: &'a [Input],
}

impl Prepared<'_> {
    pub fn scalar(&self) -> Vec<Output> {
        let mut result: Vec<_> = self
            .input
            .iter()
            .map(|event| Output {
                event_id: event.event_id,
                mask: 0,
                status: 0,
            })
            .collect();
        let k = usize::from(self.job.k);
        for lane in 0..self.job.policies {
            let bit = 1u32 << lane;
            if self.job.active & bit == 0 {
                continue;
            }
            let mut groups = vec![VecDeque::with_capacity(k); usize::from(self.job.groups)];
            for (event, answer) in self.input.iter().zip(&mut result) {
                if !event.base_match || event.mask & bit == 0 {
                    continue;
                }
                let queue = &mut groups[event.group as usize];
                if queue.len() == k {
                    queue.pop_front();
                }
                queue.push_back(event.timestamp);
                if queue.len() == k
                    && queue
                        .front()
                        .is_some_and(|t| event.timestamp - t <= self.job.window_ms)
                {
                    answer.mask |= bit;
                }
            }
        }
        result
    }

    pub fn shared(&self) -> Vec<Output> {
        self.dense(false)
    }

    pub fn optimized(&self) -> Vec<Output> {
        self.dense(true)
    }

    fn dense(&self, sparse: bool) -> Vec<Output> {
        let width = usize::from(self.job.policies);
        let k = usize::from(self.job.k);
        let states = width * usize::from(self.job.groups);
        let mut times = vec![0; states * k];
        let mut next = vec![0; states];
        let mut counts = vec![0; states];
        self.input
            .iter()
            .map(|event| {
                let mut mask = 0;
                if event.base_match {
                    let start = event.group as usize * width;
                    let mut selected = event.mask;
                    let mut index = 0;
                    while selected != 0 {
                        if sparse {
                            index = selected.trailing_zeros() as usize;
                        }
                        let bit = 1u32 << index;
                        if selected & bit != 0 {
                            selected &= !bit;
                            let position = start + index;
                            times[position * k + next[position]] = event.timestamp;
                            next[position] = (next[position] + 1) % k;
                            counts[position] = (counts[position] + 1).min(k);
                            let oldest = times[position * k + next[position]];
                            if counts[position] == k
                                && event.timestamp - oldest <= self.job.window_ms
                            {
                                mask |= bit;
                            }
                        }
                        if !sparse {
                            index += 1;
                        }
                    }
                }
                Output {
                    event_id: event.event_id,
                    mask,
                    status: 0,
                }
            })
            .collect()
    }
}
