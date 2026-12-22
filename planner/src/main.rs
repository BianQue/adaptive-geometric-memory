use pathfinding::prelude::{astar, dijkstra};
use std::{env, fs, time::Instant};
const W: usize = 256;
const N: usize = W * W;
const KEYS: usize = N / 32;
const R: usize = 4;
const HALF: [usize; 9] = [0, 2, 3, 3, 4, 3, 3, 2, 0];
const MODES: [&str; 9] = [
    "scan", "bits", "memo", "eager", "reset", "keep", "tiny", "counts", "gate",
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
struct Memory {
    mode: usize,
    cap: usize,
    z: Vec<u8>,
    bits: Vec<u32>,
    memo: Vec<u8>,
    cache: Vec<u32>,
    tag: Vec<u16>,
    seen: Vec<u8>,
    epoch: u8,
    stat: Stat,
}
impl Memory {
    fn new(mode: usize) -> Self {
        let cap = if mode == 6 { 256 } else { KEYS };
        let mask = matches!(mode, 3..=6 | 8);
        Self {
            mode,
            cap,
            z: vec![0; N],
            bits: vec![0; KEYS + 2],
            memo: vec![0; if matches!(mode, 2 | 7) { N } else { 0 }],
            cache: vec![0; if mask { cap } else { 0 }],
            tag: vec![u16::MAX; if mask { cap } else { 0 }],
            seen: vec![0; if mask { cap } else { 0 }],
            epoch: 0,
            stat: Stat::default(),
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
        self.epoch += 1;
        self.stat.updates = delta.len();
        if self.mode == 2 {
            self.memo.fill(0)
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
            for mode in 0..MODES.len() {
                let mut m = Memory::new(mode);
                for (i, f) in frames.iter().enumerate() {
                    m.update(&f.delta);
                    let mut j = 0;
                    let path = solve(&mut m, f, ast, |p, b| {
                        assert_eq!(trace[i][j], (p, b));
                        j += 1;
                    });
                    assert_eq!(j, trace[i].len());
                    assert_eq!(path, truth[i]);
                }
            }
            for rep in 0..=num {
                for round in 0..MODES.len() {
                    let mode = (round + rep + first) % MODES.len();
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
