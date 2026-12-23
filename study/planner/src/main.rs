use pathfinding::prelude::{astar, dijkstra};
use std::{env, fs, time::Instant};
const W: usize = 256;
const N: usize = W * W;
const KEYS: usize = N / 32;
const R: usize = 4;
const HALF: [usize; 9] = [0, 2, 3, 3, 4, 3, 3, 2, 0];
const MODES: [&str; 21] = [
    "scan",
    "bits",
    "memo",
    "eager",
    "reset",
    "keep",
    "tiny",
    "counts",
    "gate",
    "signed",
    "invalidate",
    "blank",
    "word",
    "simple",
    "flush",
    "retain",
    "prior",
    "history",
    "epoch",
    "push",
    "pull",
];
#[derive(Default)]
struct Stat {
    q: usize,
    build: usize,
    hits: usize,
    cross: usize,
    evict: usize,
    invalid: usize,
    updates: usize,
    insert: usize,
}
struct Frame {
    start: usize,
    goal: usize,
    delta: Vec<usize>,
}
fn load(p: &str) -> Vec<(usize, Vec<Frame>)> {
    let buf = fs::read(p).unwrap();
    let mut data = &buf[..];
    fn num(s: &mut &[u8]) -> usize {
        let (v, t) = s.split_at(4);
        *s = t;
        u32::from_le_bytes(v.try_into().unwrap()) as usize
    }
    let mut result = Vec::new();
    while !data.is_empty() {
        let first = num(&mut data);
        let n = num(&mut data);
        let mut frames = Vec::new();
        let mut old = vec![0; N];
        for _ in 0..n {
            let start = num(&mut data);
            let goal = num(&mut data);
            let (z, t) = data.split_at(N);
            data = t;
            let delta = (0..N).filter(|&p| z[p] != old[p]).collect();
            old.copy_from_slice(z);
            frames.push(Frame { start, goal, delta });
        }
        result.push((first, frames));
    }
    result
}
fn key(p: usize) -> usize {
    p / 32
}
fn slot(k: usize, cap: usize) -> usize {
    (k ^ (k >> 6)) & (cap - 1)
}
fn valid(p: usize) -> bool {
    (R..W - R).contains(&(p % W)) && (R..W - R).contains(&(p / W))
}
fn brute(z: &[u8], p: usize) -> bool {
    HALF.iter().enumerate().any(|(i, &r)| {
        let j = p + i * W - R * W;
        z[j - r..=j + r].contains(&1)
    })
}
fn affected(p: usize, mut visit: impl FnMut(usize)) {
    let x = p % W;
    let y = p / W;
    for (i, &h) in HALF.iter().enumerate() {
        let yy = y + i;
        if !(2 * R..W).contains(&yy) {
            continue;
        }
        let a = (yy - R) * 8 + x.saturating_sub(h) / 32;
        let b = (yy - R) * 8 + (x + h).min(W - 1) / 32;
        visit(a);
        if a != b {
            visit(b)
        }
    }
}
fn influence(p: usize, mut visit: impl FnMut(usize)) {
    let x = p % W;
    let y = p / W;
    for (i, &h) in HALF.iter().enumerate() {
        let yy = y + i;
        if !(2 * R..W).contains(&yy) {
            continue;
        }
        for xx in x.saturating_sub(h)..=(x + h).min(W - 1) {
            visit((yy - R) * W + xx);
        }
    }
}
struct Controller {
    previous: usize,
    unique: usize,
    reused: usize,
    rho: f64,
    retain: bool,
}
impl Controller {
    fn advance(&mut self, epoch: u8, mode: usize, flips: usize) {
        // Finish measuring epoch t-1 before making the decision for t.
        if epoch > 2 {
            self.rho = 0.5 * self.rho + 0.5 * self.reused as f64 / self.previous.max(1) as f64;
        }
        self.previous = self.unique;
        self.unique = 0;
        self.reused = 0;
        self.retain = epoch > 1
            && match mode {
                15 => true,
                16 => self.previous >= flips,
                17 => self.rho * self.previous as f64 >= flips as f64,
                _ => false,
            };
    }
}
struct Memory {
    ctrl: Controller,
    mode: usize,
    cap: usize,
    z: Vec<u8>,
    bits: Vec<u32>,
    memo: Vec<u8>,
    cache: Vec<u32>,
    tag: Vec<u16>,
    seen: Vec<u8>,
    epoch: u8,
    changed: Vec<u8>,
    stat: Stat,
    known: Vec<u32>,
}
impl Memory {
    fn new(mode: usize) -> Self {
        let cap = if mode == 6 { 256 } else { KEYS };
        let mask = matches!(mode, 3..=6 | 8);
        Self {
            ctrl: Controller {
                previous: 0,
                unique: 0,
                reused: 0,
                rho: 0.5,
                retain: false,
            },
            mode,
            cap,
            z: vec![0; N],
            bits: vec![0; KEYS + 2],
            memo: vec![0; if matches!(mode, 2 | 7) { N } else { 0 }],
            cache: vec![0; if mask || mode >= 9 { cap } else { 0 }],
            tag: vec![u16::MAX; if mask { cap } else { 0 }],
            seen: vec![0; if mask || mode >= 14 { cap } else { 0 }],
            epoch: 0,
            changed: vec![0; if mode == 20 { KEYS } else { 0 }],
            stat: Stat::default(),
            known: vec![0; if (9..=17).contains(&mode) { KEYS } else { 0 }],
        }
    }
    fn row(&self, k: usize) -> u64 {
        ((self.bits[k] as u64) >> 28)
            | ((self.bits[k + 1] as u64) << 4)
            | ((self.bits[k + 2] as u64) << 36)
    }
    fn word(&self, k: usize) -> u32 {
        let mut a = 0u64;
        for (i, h) in HALF.iter().enumerate() {
            let b = self.row(k + i * 8 - 32);
            a |= match h {
                0 => b,
                2 => {
                    let v = b | (b << 1) | (b >> 1);
                    v | (v << 1) | (v >> 1)
                }
                3 => {
                    let v = b | (b << 1) | (b >> 1);
                    v | (v << 2) | (v >> 2)
                }
                _ => {
                    let v = b | (b << 1) | (b >> 1);
                    v | (v << 3) | (v >> 3)
                }
            };
        }
        (a >> 4) as u32
    }
    fn point(&self, p: usize) -> bool {
        let x = p % 32;
        let k = key(p);
        for (i, &h) in HALF.iter().enumerate() {
            if (self.row(k + i * 8 - 32) >> (x + 4 - h)) & ((1 << (2 * h + 1)) - 1) != 0 {
                return true;
            }
        }
        false
    }
    fn update(&mut self, delta: &[usize]) {
        self.stat = Stat::default();
        self.epoch = self
            .epoch
            .checked_add(1)
            .expect("start a new window before epoch wrap");
        self.stat.updates = delta.len();
        if self.mode == 2 {
            self.memo.fill(0)
        }
        if self.mode == 11 {
            self.known.fill(0);
        }
        let flush = self.mode == 4 || (self.mode == 8 && delta.len() > 32);
        if flush {
            self.tag.fill(u16::MAX)
        }
        for &p in delta {
            self.z[p] ^= 1;
            self.bits[key(p) + 1] ^= 1 << (p % 32);
            self.stat.insert += self.z[p] as usize;
            if self.mode == 7 {
                influence(p, |j| {
                    if self.z[p] != 0 {
                        self.memo[j] += 1
                    } else {
                        self.memo[j] -= 1
                    }
                })
            }
            if matches!(self.mode, 5 | 6 | 8) && !flush {
                affected(p, |k| {
                    let s = slot(k, self.cap);
                    if self.tag[s] == k as u16 {
                        self.tag[s] = u16::MAX;
                        self.stat.invalid += 1;
                    }
                })
            }
        }
        if self.mode == 19 && self.epoch > 1 {
            for &p in delta {
                affected(p, |k| self.seen[k] = 0);
            }
        }
        if self.mode == 20 && self.epoch > 1 {
            for &p in delta {
                let x = p % W;
                let k = key(p);
                self.changed[k] = self.epoch;
                if x % 32 < R && x >= 32 {
                    self.changed[k - 1] = self.epoch;
                }
                if x % 32 >= 32 - R && x < W - 32 {
                    self.changed[k + 1] = self.epoch;
                }
            }
        }
        if (13..=17).contains(&self.mode) {
            if self.mode >= 14 {
                self.ctrl.advance(self.epoch, self.mode, delta.len());
            }
            if self.ctrl.retain {
                for &p in delta {
                    affected(p, |k| self.known[k] = 0);
                }
            } else if self.epoch > 1 {
                self.known.fill(0);
            }
        }
        if self.mode == 12 {
            for &p in delta {
                affected(p, |k| self.known[k] = 0);
            }
        }
        if self.mode == 9 || self.mode == 10 {
            for &p in delta {
                if self.mode == 10 || self.z[p] == 0 {
                    influence(p, |j| self.known[key(j)] &= !(1u32 << (j % 32)));
                }
            }
            if self.mode == 9 {
                for &p in delta {
                    if self.z[p] != 0 {
                        influence(p, |j| {
                            let bit = 1u32 << (j % 32);
                            self.known[key(j)] |= bit;
                            self.cache[key(j)] |= bit;
                        });
                    }
                }
            }
        }
        if self.mode == 3 {
            for k in 32..KEYS - 32 {
                self.cache[k] = self.word(k);
                self.stat.build += 1;
            }
        }
    }
    fn ask(&mut self, p: usize) -> bool {
        self.stat.q += 1;
        let k = key(p);
        let bit = 1 << (p % 32);
        match self.mode {
            0 => brute(&self.z, p),
            1 => self.point(p),
            2 => {
                if self.memo[p] == 0 {
                    self.stat.build += 1;
                    self.memo[p] = 1 + brute(&self.z, p) as u8;
                } else {
                    self.stat.hits += 1;
                }
                self.memo[p] == 2
            }
            3 => self.cache[k] & bit != 0,
            7 => self.memo[p] > 0,
            18..=20 => {
                let last = self.seen[k];
                if last != self.epoch {
                    let reuse = last != 0
                        && match self.mode {
                            19 => true,
                            20 => (0..9).all(|i| self.changed[k + i * 8 - 32] <= last),
                            _ => false,
                        };
                    if reuse {
                        self.stat.cross += 1;
                        self.stat.hits += 1;
                    } else {
                        self.cache[k] = self.word(k);
                        self.stat.build += 1;
                    }
                    self.seen[k] = self.epoch;
                } else {
                    self.stat.hits += 1;
                }
                self.cache[k] & bit != 0
            }
            9..=17 => {
                if self.mode >= 14 && self.seen[k] != self.epoch {
                    self.ctrl.unique += 1;
                    if self.epoch > 1
                        && self.seen[k] == self.epoch - 1
                        && (!self.ctrl.retain || self.known[k] != 0)
                    {
                        self.ctrl.reused += 1;
                    }
                    self.seen[k] = self.epoch;
                }
                if self.known[k] & bit == 0 {
                    self.stat.build += 1;
                    self.cache[k] = self.word(k);
                    self.known[k] = u32::MAX;
                } else {
                    self.stat.hits += 1;
                }
                self.cache[k] & bit != 0
            }
            _ => {
                let s = slot(k, self.cap);
                if self.tag[s] != k as u16 {
                    self.stat.build += 1;
                    if self.tag[s] != u16::MAX {
                        self.stat.evict += 1;
                    }
                    self.cache[s] = self.word(k);
                    self.tag[s] = k as u16;
                    self.seen[s] = self.epoch;
                } else {
                    self.stat.hits += 1;
                    if self.seen[s] != self.epoch {
                        self.stat.cross += 1;
                        self.seen[s] = self.epoch;
                    }
                }
                self.cache[s] & bit != 0
            }
        }
    }
}
fn solve(
    m: &mut Memory,
    f: &Frame,
    astar_mode: bool,
    mut tap: impl FnMut(usize, bool),
) -> Option<(Vec<usize>, u32)> {
    let mut blocked = |p| {
        let b = m.ask(p);
        tap(p, b);
        b
    };
    if blocked(f.start) || blocked(f.goal) {
        return None;
    }
    let mut next = |&p: &usize| {
        [p - 1, p + 1, p - W, p + W]
            .into_iter()
            .filter(|&j| valid(j) && !blocked(j))
            .map(|j| (j, 1u32))
            .collect::<Vec<_>>()
    };
    let goal = |p: &usize| *p == f.goal;
    if astar_mode {
        astar(
            &f.start,
            &mut next,
            |&p| ((p % W).abs_diff(f.goal % W) + (p / W).abs_diff(f.goal / W)) as u32,
            goal,
        )
    } else {
        dijkstra(&f.start, &mut next, goal)
    }
}
fn main() {
    let args: Vec<_> = env::args().collect();
    let site = &args[1];
    let num: usize = args[2].parse().unwrap();
    let external = args.get(3).is_some_and(|v| v == "external");
    let runtime = external || args.get(3).is_some_and(|v| v == "runtime");
    let follow = args.get(3).is_some_and(|v| v == "follow");
    let methods: &[usize] = if external {
        &[13, 14, 15, 17, 18, 19, 20]
    } else if runtime {
        &[13, 14, 15, 16, 17]
    } else if follow {
        &[0, 9, 10, 11, 12, 7, 1]
    } else {
        &[0, 1, 2, 3, 4, 5, 6, 7, 8]
    };
    let data = load(&format!("data/planner/{site}.bin"));
    println!("site,first,planner,mode,rep,ns,q,build,hits,cross,evict,invalid,updates,inserts,solved,cost,stale,false_clear");
    for (first, frames) in data {
        for ast in [true, false] {
            let planner = if ast { "astar" } else { "dijkstra" };
            let mut truth = Vec::new();
            let mut trace = Vec::new();
            let mut stale = vec![None; KEYS];
            let mut gold = Memory::new(0);
            let mut events = Vec::<u32>::new();
            let mut costs = Vec::new();
            let mut bad = 0;
            let mut false_clear = 0;
            for f in &frames {
                gold.update(&f.delta);
                let mut q = Vec::new();
                let path = solve(&mut gold, f, ast, |p, b| q.push((p, b)));
                for &(p, b) in &q {
                    let k = key(p);
                    let before =
                        *stale[k].get_or_insert_with(|| gold.word(k)) & (1 << (p % 32)) != 0;
                    if before != b {
                        bad += 1;
                        if b {
                            false_clear += 1;
                        }
                    }
                    events.push(p as u32 | ((b as u32) << 16));
                }
                events.push(u32::MAX);
                costs.push(path.as_ref().map_or(-1, |v| v.1 as i32));
                truth.push(path);
                trace.push(q);
            }
            fs::write(
                format!("data/planner/{site}_{first}_{planner}.cost"),
                costs
                    .iter()
                    .flat_map(|x| x.to_le_bytes())
                    .collect::<Vec<_>>(),
            )
            .unwrap();
            let file = format!("data/planner/{site}_{first}_{planner}.trace");
            fs::write(
                file,
                events
                    .iter()
                    .flat_map(|x| x.to_le_bytes())
                    .collect::<Vec<_>>(),
            )
            .unwrap();
            let mut records = String::new();
            for &mode in methods {
                let mut m = Memory::new(mode);
                for (i, f) in frames.iter().enumerate() {
                    m.update(&f.delta);
                    let mut j = 0;
                    let path = solve(&mut m, f, ast, |p, b| {
                        assert_eq!(trace[i][j], (p, b));
                        j += 1;
                    });
                    if runtime {
                        records.push_str(&format!(
                            "{site},{first},{planner},{i},{},{},{},{},{},{},{},{}\n",
                            MODES[mode],
                            m.stat.updates,
                            m.ctrl.previous,
                            m.ctrl.rho,
                            m.ctrl.retain as u8,
                            m.ctrl.unique,
                            m.ctrl.reused,
                            m.stat.build
                        ));
                    }
                    assert_eq!(j, trace[i].len());
                    assert_eq!(path, truth[i]);
                }
            }
            if runtime {
                fs::write(
                    format!("data/planner/{site}_{first}_{planner}.actions"),
                    records,
                )
                .unwrap();
            }
            if follow {
                let mut profile = String::new();
                for &mode in methods {
                    let mut m = Memory::new(mode);
                    for (i, f) in frames.iter().enumerate() {
                        let begin = Instant::now();
                        m.update(&f.delta);
                        let update = begin.elapsed().as_nanos();
                        let begin = Instant::now();
                        let path = solve(&mut m, f, ast, |_, _| {});
                        let search = begin.elapsed().as_nanos();
                        assert_eq!(path, truth[i]);
                        profile.push_str(&format!(
                            "{site},{first},{planner},{i},{},{update},{search},{},{}\n",
                            MODES[mode], m.stat.build, m.stat.q
                        ));
                    }
                }
                fs::write(
                    format!("data/planner/{site}_{first}_{planner}.profile"),
                    profile,
                )
                .unwrap();
            }
            for rep in 0..=num {
                for round in 0..methods.len() {
                    let mode = methods[(round + rep + first) % methods.len()];
                    let begin = Instant::now();
                    let mut m = Memory::new(mode);
                    let mut totals = [0usize; 10];
                    for f in &frames {
                        m.update(&f.delta);
                        let path = solve(&mut m, f, ast, |_, _| {});
                        let s = &m.stat;
                        for (sum, val) in totals.iter_mut().zip([
                            s.q,
                            s.build,
                            s.hits,
                            s.cross,
                            s.evict,
                            s.invalid,
                            s.updates,
                            s.insert,
                            path.is_some() as usize,
                            path.as_ref().map_or(0, |v| v.1 as usize),
                        ]) {
                            *sum += val;
                        }
                        std::hint::black_box(path);
                    }
                    drop(m);
                    let ns = begin.elapsed().as_nanos();
                    if rep == 0 {
                        continue;
                    }
                    assert_eq!(totals[0], trace.iter().map(Vec::len).sum());
                    assert_eq!(totals[8], costs.iter().filter(|x| **x >= 0).count());
                    assert_eq!(
                        totals[9],
                        costs.iter().filter(|x| **x >= 0).map(|x| *x as usize).sum()
                    );
                    println!(
                        "{site},{first},{planner},{},{rep},{ns},{},{bad},{false_clear}",
                        MODES[mode],
                        totals.map(|x| x.to_string()).join(",")
                    );
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn insertions_deletions_and_evictions() {
        for mode in 0..MODES.len() {
            let mut m = Memory::new(mode);
            let mut occupied = vec![false; N];
            for edits in [
                vec![],
                vec![0, 31, 32, 255, 256, 1024, N - 1, 3104, 3105, 32768],
                vec![0, 32, 255, 256, 3104, 3103, 32768, 32769],
                vec![31, 1024, N - 1, 3105, 3103, 32769],
            ] {
                for &j in &edits {
                    occupied[j] = !occupied[j];
                }
                m.update(&edits);
                let active: Vec<usize> = (0..N).filter(|&j| occupied[j]).collect();
                for i in (0..N).filter(|&j| valid(j)) {
                    let hit = active.iter().any(|&j| {
                        (j % W).abs_diff(i % W).pow(2) + (j / W).abs_diff(i / W).pow(2) <= 16
                    });
                    assert_eq!(m.ask(i), hit, "mode {mode} at {i}");
                }
            }
        }
    }
}
