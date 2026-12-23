const Y: usize = 48;
const Z: usize = 36;
const N: usize = Y * Z;
const CAP: u8 = 36;
fn transform(src: &[u8], dst: &mut [u8], tmp: &mut [u8]) {
    for (u, v) in src.chunks_exact(Z).zip(tmp.chunks_exact_mut(Z)) {
        let mut d = 6u8;
        for j in 0..Z {
            d = if u[j] != 0 { 0 } else { (d + 1).min(6) };
            v[j] = d * d;
        }
        d = 6;
        for j in (0..Z).rev() {
            d = if u[j] != 0 { 0 } else { (d + 1).min(6) };
            v[j] = v[j].min(d * d);
        }
    }
    dst.copy_from_slice(tmp);
    for j in 1..6usize {
        let w = (j * j) as u8;
        for (a, b) in dst[j * Z..].iter_mut().zip(tmp.iter()) {
            *a = (*a).min(*b + w);
        }
        for (a, b) in dst.iter_mut().zip(tmp[j * Z..].iter()) {
            *a = (*a).min(*b + w);
        }
    }
}
// For changes in [a,b), outputs outside [a-5,b+5) cannot change.
// Transform another five rows of inputs on each side, but commit only affected outputs.
fn repair(src: &[u8], saved: &[u8], dst: &mut [u8], tmp: &mut [u8], scratch: &mut [u8]) {
    let mut rows = src.chunks_exact(Z).zip(saved.chunks_exact(Z));
    let first = rows.position(|(a, b)| a != b).expect("changed plane");
    let after = rows
        .rev()
        .position(|(a, b)| a != b)
        .map_or(first + 1, |k| Y - k);
    let lo = first.saturating_sub(5);
    let hi = (after + 5).min(Y);
    let a = lo.saturating_sub(5);
    let b = (hi + 5).min(Y);
    if b - a >= 40 {
        transform(src, dst, tmp);
    } else {
        let n = (b - a) * Z;
        transform(&src[a * Z..b * Z], &mut scratch[..n], &mut tmp[..n]);
        dst[lo * Z..hi * Z].copy_from_slice(&scratch[(lo - a) * Z..(hi - a) * Z]);
    }
}
fn direct(bits: &[u64], x: usize, y: usize, z: usize) -> u8 {
    let mut d = CAP;
    for dx in [0i32, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5] {
        let u = (dx * dx) as u8;
        if u >= d {
            break;
        }
        let tx = x.wrapping_add_signed(dx as isize);
        for dy in [0i32, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5] {
            let w = u + (dy * dy) as u8;
            if w >= d {
                break;
            }
            let ty = y.wrapping_add_signed(dy as isize);
            if ty >= Y {
                continue;
            }
            let row = bits[tx * Y + ty];
            if row == 0 {
                continue;
            }
            let h = (row >> z)
                .trailing_zeros()
                .min((row << (63 - z)).leading_zeros())
                .min(6) as u8;
            d = d.min(w + h * h);
        }
    }
    d
}
#[no_mangle]
pub unsafe extern "C" fn field(
    mode: u32,
    ptr: *const u8,
    prev: *mut u8,
    planes: *mut u8,
    valid: *mut u8,
    rows: *mut u64,
    q: *const i32,
    len: usize,
    result: *mut u8,
) -> u32 {
    const L: usize = 23;
    let src = std::slice::from_raw_parts(ptr, N * L);
    let old = std::slice::from_raw_parts_mut(prev, N * L);
    let cache = if mode == 2 {
        &mut [][..]
    } else {
        std::slice::from_raw_parts_mut(planes, N * L)
    };
    let flags = std::slice::from_raw_parts_mut(valid, L);
    let bits = if mode == 2 {
        std::slice::from_raw_parts_mut(rows, L * Y)
    } else {
        &mut [][..]
    };
    let points = std::slice::from_raw_parts(q, len * 3);
    let out = std::slice::from_raw_parts_mut(result, len);
    let relevant = if mode == 3 {
        let (mut lo, mut hi) = (Y, 0);
        for point in points.chunks_exact(3) {
            let y = point[1] as usize;
            if (1..Y - 1).contains(&y) {
                lo = lo.min(y);
                hi = hi.max(y);
            }
        }
        if hi == 0 {
            0..0
        } else {
            lo.saturating_sub(5) * Z..(hi + 6).min(Y) * Z
        }
    } else {
        0..N
    };
    let mut tmp = [0u8; N];
    let mut scratch = [0u8; N];
    let mut builds = 0;
    for (i, b) in src.chunks_exact(N).enumerate() {
        let saved = &mut old[i * N..(i + 1) * N];
        if mode != 0 && flags[i] != 0 && saved[relevant.clone()] == b[relevant.clone()] {
            continue;
        }
        if mode == 4 && flags[i] != 0 {
            repair(
                b,
                saved,
                &mut cache[i * N..(i + 1) * N],
                &mut tmp,
                &mut scratch,
            );
            saved.copy_from_slice(b);
            builds += 1;
            continue;
        }
        if mode != 0 {
            saved.copy_from_slice(b);
            flags[i] = 1;
        }
        builds += 1;
        if mode == 2 {
            for (row, r) in b.chunks_exact(Z).zip(&mut bits[i * Y..]) {
                *r = row.iter().rev().fold(0u64, |a, &v| a * 2 + v as u64);
            }
        } else {
            transform(b, &mut cache[i * N..(i + 1) * N], &mut tmp);
        }
    }
    for (v, p) in out.iter_mut().zip(points.chunks_exact(3)) {
        let x = p[0] as usize;
        let y = p[1] as usize;
        let z = p[2] as usize;
        *v = if !(1..Y - 1).contains(&y) || !(1..Z - 1).contains(&z) {
            0
        } else if mode == 2 {
            direct(bits, x, y, z)
        } else {
            let k = (x - 5) * N + y * Z + z;
            let mut d = CAP;
            for (j, w) in [25, 16, 9, 4, 1, 0, 1, 4, 9, 16, 25]
                .into_iter()
                .enumerate()
            {
                d = d.min(cache[k + j * N] + w);
            }
            d
        };
    }
    builds
}
