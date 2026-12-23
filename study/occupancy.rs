use std::collections::VecDeque;

// The caller passes a contiguous 12 x 20 x 28 boolean array.
#[no_mangle]
pub unsafe extern "C" fn next_step(mask: *const u8, start: usize, goal: usize) -> usize {
    let blocked = std::slice::from_raw_parts(mask, 6720);
    if blocked[start] != 0 || blocked[goal] != 0 || start == goal {
        return start;
    }
    let mut dist = [u16::MAX; 6720];
    let mut queue = VecDeque::from([goal]);
    dist[goal] = 0;
    let adjacent = |i: usize| {
        let z = i / 560;
        let y = i / 28 % 20;
        let x = i % 28;
        [
            if z > 0 { i - 560 } else { i },
            if y > 0 { i - 28 } else { i },
            if x > 0 { i - 1 } else { i },
            if x < 27 { i + 1 } else { i },
            if y < 19 { i + 28 } else { i },
            if z < 11 { i + 560 } else { i },
        ]
    };
    while let Some(i) = queue.pop_front() {
        if i == start {
            return adjacent(i)
                .into_iter()
                .find(|&n| dist[n] == dist[i] - 1)
                .unwrap();
        }
        for n in adjacent(i) {
            if blocked[n] == 0 && dist[n] == u16::MAX {
                dist[n] = dist[i] + 1;
                queue.push_back(n);
            }
        }
    }
    start
}
