// V32 camera-space endpoint map. Inputs are contiguous, row-major arrays.
const X: usize = 80;
const Y: usize = 60;
const Z: usize = 64;
const N: usize = X * Y * Z;

#[no_mangle]
pub unsafe extern "C" fn project(depth: *const u16, out: *mut u8) {
    let pixels = std::slice::from_raw_parts(depth, 640 * 480);
    let map = std::slice::from_raw_parts_mut(out, N);
    map.fill(0);
    for (v, row) in pixels.chunks_exact(640).enumerate() {
        for (u, &d) in row.iter().enumerate() {
            let d = d as i32;
            if d == 0 || d >= 3200 {
                continue;
            }
            let x = 40 + ((2 * u as i32 - 639) * d).div_euclid(52500);
            let y = 30 + ((2 * v as i32 - 479) * d).div_euclid(52500);
            if (0..80).contains(&x) && (0..60).contains(&y) {
                map[(x as usize * Y + y as usize) * Z + d as usize / 50] = 1;
            }
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn revise(a: *const u8, b: *const u8, counts: *mut i16) -> u32 {
    let prev = std::slice::from_raw_parts(a, N);
    let now = std::slice::from_raw_parts(b, N);
    let out = std::slice::from_raw_parts_mut(counts, N);
    let mut edits = 0;
    for i in 0..N {
        if prev[i] == now[i] {
            continue;
        }
        edits += 1;
        let delta = now[i] as i16 - prev[i] as i16;
        let (x, y, z) = (i / (Y * Z), (i / Z) % Y, i % Z);
        for u in x.saturating_sub(2)..=(x + 2).min(X - 1) {
            for v in y.saturating_sub(2)..=(y + 2).min(Y - 1) {
                let r = x.abs_diff(u).pow(2) + y.abs_diff(v).pow(2);
                if r > 4 {
                    continue;
                }
                let h = match r {
                    0 => 2,
                    4 => 0,
                    _ => 1,
                };
                let j = (u * Y + v) * Z;
                for k in z.saturating_sub(h)..=(z + h).min(Z - 1) {
                    out[j + k] += delta;
                }
            }
        }
    }
    edits
}
