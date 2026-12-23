import numpy as np
from contact import capture, simulator, execute, rescan
from memory import (build, plan, decide, tile_reader, pack_zeros, unpack_zeros,
                    pack_adaptive, unpack_adaptive, interleave, METHODS, EXTRA)
from scenes import Query, oracle


def checks():
    rng = np.random.default_rng(511)
    z = rng.integers(0, 32768, (100000,4)) >> rng.integers(0,16,(100000,1))
    z[rng.random(z.shape)<.28] = 0
    p = rng.integers(0,64,z.shape)
    restored, first, b = unpack_adaptive(pack_adaptive(z,p))
    revised, last, k = unpack_zeros(pack_zeros(z,p))
    assert np.array_equal(restored,z) and np.array_equal(revised,z)
    assert (b[:,None]<=k).all()
    m = interleave(p//8, p%8)
    for value,bits in [(first,b[:,None]),(last,k)]:
        assert np.array_equal(m >> (6-bits),value >> (6-bits))
    for i in range(6):
        depth = rng.integers(0,32768,(128,128),dtype=np.uint16)
        if i % 2:
            depth[:] = rng.choice([0,1,500,501,32767],size=depth.shape)
        qs = [Query(y,x,r,t) for y,x in [(32,32),(63,64),(76,77)]
              for r in (0,1,7,8,16,31) for t in (1,2,499,500,502,32766)]
        for name in METHODS+EXTRA:
            for q,w in zip(qs,plan(qs,build(depth,name),name)):
                observed = []
                def read(y,x):
                    observed.append((y,x))
                    return tile_reader(depth)(y,x)
                decision,n = decide(q,w,read)
                assert n==len(observed)==len(set(observed))
                assert decision==(oracle(depth,q)>q.reach)
                if n:
                    assert decide(q,w,read,n-1) == (None, n-1)
    empty = np.empty((0,5))
    wire = np.array([[202.,200.,.45,8.,130.]])
    q = Query(50,50,5,320)
    assert np.array_equal(capture(empty),capture(wire))
    assert oracle(capture(wire),q)>320
    assert not execute(*simulator(empty,5),q)
    assert execute(*simulator(wire,5),q)
    assert not rescan(wire,q,.5)[0]
    fresh = capture(np.array([[200.,200.,8.,8.,130.]]))
    work = plan([q],build(capture(empty),"zeros"),"zeros")[0]
    assert decide(q,work,tile_reader(fresh))==(True,0)
    assert oracle(fresh,q)<=320
    print("100000 encoding pairs, 5832 boundary decisions, budget limits, invisible obstacle and stale-index counterexamples passed")


if __name__=="__main__":
    checks()
