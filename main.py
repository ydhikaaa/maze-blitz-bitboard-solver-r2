"""64-Maze Blitz: fastest Python solver.

Bidirectional bitboard BFS over the whole grid held as one padded big
integer (stride = C + 1, one wall column per row so shifts never wrap
between rows).  Long degree-2 corridors are walked cell by cell in
scalar arithmetic instead of paying a whole-grid bigint expansion per
layer, which is what makes serpentine and braided mazes cheap.  A maze
with no walls at all is answered by Manhattan distance.

Reads /input/<id>.in (or $MAKEFUN_INPUT_DIR), writes /output/<id>.out
(or $MAKEFUN_OUTPUT_DIR).  Standard library only, one file.
"""

import os

_TAB = bytes.maketrans(b'.SE#', b'\x01\x01\x01\x00')
_TAB01 = bytes.maketrans(b'.SE#', b'1110')


def _nbrs(cur, wb, stride):
    """Open neighbour indices of cell cur (padded walk-bytes layout)."""
    out = []
    if wb[cur + stride - 1]:
        out.append(cur - 1)
    if wb[cur + stride + 1]:
        out.append(cur + 1)
    if wb[cur]:
        out.append(cur - stride)
    if wb[cur + 2 * stride]:
        out.append(cur + stride)
    return out


def _walk(mine, theirs, wb, stride, nbits, nbytes):
    """Walk a degree-2 corridor from a single-cell frontier.

    mine / theirs are [vis, front, hist, depth] lists.  Returns
    (walked, candidate): walked is False when the frontier cell is not
    a corridor start (exactly two open neighbours, one visited); a walk
    advances the frontier along the chain, one layer per cell, and
    candidate is the shortest path found by meeting the other side
    (or None).  Along a chain the meeting sums are non-decreasing, so
    the first hit is the best one on this walk.
    """
    vis, front, hist, depth = mine
    cur = front.bit_length() - 1
    ns = _nbrs(cur, wb, stride)
    if len(ns) != 2:
        return False, None
    v0 = (vis >> ns[0]) & 1
    v1 = (vis >> ns[1]) & 1
    if v0 + v1 != 1:
        return False, None
    prev = ns[0] if v0 else ns[1]
    nxt = ns[1] if v0 else ns[0]
    ovb = theirs[0].to_bytes(nbytes, 'little')
    ohist = theirs[2]
    seen = bytearray(nbits)
    seen[cur] = 1
    cb = bytearray(nbytes)
    steps = 0
    cand = None
    while True:
        if seen[nxt]:
            break
        if steps == 1 and ((vis >> nxt) & 1):
            break
        prev, cur = cur, nxt
        steps += 1
        seen[cur] = 1
        cb[cur >> 3] |= 1 << (cur & 7)
        hist.append(1 << cur)
        if cand is None and ((ovb[cur >> 3] >> (cur & 7)) & 1):
            bit = 1 << cur
            m = -1
            for k in range(len(ohist)):
                if bit & ohist[k]:
                    m = k
                    break
            cand = depth + steps + m
        ns = _nbrs(cur, wb, stride)
        if len(ns) != 2:
            break
        nxt = ns[0] if ns[1] == prev else ns[1]
    mine[0] = vis | int.from_bytes(bytes(cb), 'little')
    mine[1] = 1 << cur
    mine[3] = depth + steps
    return True, cand


def _bfs(walk, s, e, wb, stride, nbits, nbytes):
    """Bidirectional BFS.  Returns the shortest path length, or -1."""
    sf = 1 << s
    ef = 1 << e
    fwd = [sf, sf, [sf], 0]
    bwd = [ef, ef, [ef], 0]
    inf = 1 << 30
    best = inf
    while True:
        if best != inf and fwd[3] + bwd[3] + 1 >= best:
            return best
        if fwd[3] < bwd[3] or (fwd[3] == bwd[3]
                               and fwd[1].bit_count() <= bwd[1].bit_count()):
            mine, theirs = fwd, bwd
        else:
            mine, theirs = bwd, fwd
        vis, front, hist, depth = mine
        if front == 0:
            return best if best != inf else -1
        walked, cand = (False, None)
        if front.bit_count() == 1:
            walked, cand = _walk(mine, theirs, wb, stride, nbits, nbytes)
        if walked:
            if cand is not None and cand < best:
                best = cand
            continue
        nf = ((front << 1) | (front >> 1)
              | (front << stride) | (front >> stride)) & walk & ~vis
        depth += 1
        if nf:
            hit = nf & theirs[0]
            if hit:
                ohist = theirs[2]
                m = -1
                for k in range(len(ohist)):
                    if hit & ohist[k]:
                        m = k
                        break
                cand = depth + m
                if cand < best:
                    best = cand
            mine[0] = vis | nf
            hist.append(nf)
            mine[1] = nf
            mine[3] = depth
        else:
            mine[1] = 0


def _solve_maze(rows, r, c):
    stride = c + 1
    nbits = r * stride
    walk = 0
    s = -1
    e = -1
    wparts = []
    for i in range(r):
        row = rows[i]
        # one bit per cell: int(s, 2) reads the first char as the top bit,
        # so reverse the row first and bit j is column j.
        walk |= int(row.translate(_TAB01)[::-1], 2) << (i * stride)
        wparts.append(row.translate(_TAB))
        wparts.append(b'\x00')
        j = row.find(b'S')
        if j >= 0:
            s = i * stride + j
        j = row.find(b'E')
        if j >= 0:
            e = i * stride + j
    if s < 0 or e < 0:
        return -1
    if walk.bit_count() == r * c:
        sr, sc = divmod(s, stride)
        er, ec = divmod(e, stride)
        return abs(sr - er) + abs(sc - ec)
    wb = b'\x00' * stride + b''.join(wparts) + b'\x00' * stride
    nbytes = (nbits + 7) // 8
    return _bfs(walk, s, e, wb, stride, nbits, nbytes)


def main():
    inp = os.environ.get('MAKEFUN_INPUT_DIR') or '/input'
    outp = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
    names = os.listdir(inp)
    name = None
    for n in names:
        if n.endswith('.in'):
            name = n
            break
    if name is None:
        name = names[0]
    with open(os.path.join(inp, name), 'rb') as fh:
        data = fh.read()
    out_name = name[:-3] + '.out' if name.endswith('.in') else name + '.out'
    toks = data.split()
    t = int(toks[0])
    pos = 1
    ans = []
    for _ in range(t):
        r = int(toks[pos])
        c = int(toks[pos + 1])
        pos += 2
        ans.append(_solve_maze(toks[pos:pos + r], r, c))
        pos += r
    with open(os.path.join(outp, out_name), 'w') as fh:
        fh.write('\n'.join(map(str, ans)) + '\n')


if __name__ == '__main__':
    main()
