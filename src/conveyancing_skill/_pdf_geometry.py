"""Geometry-only heuristics for candidate tables, in top-origin PDF points."""
from collections import defaultdict
from itertools import pairwise

from .engine import LegalReviewRequired


def _segments(lines):
    """Snap almost coincident rulings and join collinear runs split by a pen width."""
    merged = []
    for axis, start, end in sorted(lines):
        if merged and axis - merged[-1][0] <= 1:
            axis = merged[-1][0]
        merged.append((axis, start, end))
    runs = []
    for axis, start, end in sorted(merged):
        if runs and runs[-1][0] == axis and start <= runs[-1][2] + 1:
            runs[-1] = (axis, runs[-1][1], max(runs[-1][2], end))
        else:
            runs.append((axis, start, end))
    return runs


def _components(edges):
    """Keep disjoint schedules on the same page separate."""
    horizontal = _segments((y, x, x1) for x, y, x1, y1 in edges if y == y1)
    vertical = _segments((x, y, y1) for x, y, x1, y1 in edges if x == x1)
    graph = defaultdict(set)
    for h, (y, left, right) in enumerate(horizontal):
        for v, (x, top, bottom) in enumerate(vertical):
            if left - 1 <= x <= right + 1 and top - 1 <= y <= bottom + 1:
                graph[h].add(~v)
                graph[~v].add(h)
    while graph:
        h_lines, v_lines = [], []
        pending = {next(iter(graph))}
        while pending:
            node = pending.pop()
            if node in graph:
                pending.update(graph.pop(node))
                if node < 0:
                    v_lines.append(vertical[~node])
                else:
                    h_lines.append(horizontal[node])
        if len(h_lines) >= 2 and len(v_lines) >= 2:
            yield h_lines, v_lines


def _walls(lines, cuts):
    """Mark the borders of elementary grid tiles covered by each line."""
    return {(axis, start) for axis, low, high in lines for start, stop in pairwise(cuts)
            if low - 1 <= start and stop <= high + 1}


def ruled(edges, limit):
    """Join tiles across missing internal rules, rejecting open or nonrectangular spans."""
    for horizontal, vertical in _components(edges):
        xs = sorted({x for x, _, _ in vertical})
        ys = sorted({y for y, _, _ in horizontal})
        width, height = len(xs) - 1, len(ys) - 1
        if width * height > limit:
            raise LegalReviewRequired('PDF table exceeds safe cell limit; inspect original')
        top = _walls(horizontal, xs)
        left = _walls(vertical, ys)
        seen = set()
        cells = []
        for y in range(height):
            for x in range(width):
                if (x, y) in seen:
                    continue
                region = set()
                pending = {(x, y)}
                closed = True
                while pending:
                    i, j = pending.pop()
                    if not (0 <= i < width and 0 <= j < height):
                        closed = False
                        continue
                    if (i, j) in region:
                        continue
                    region.add((i, j))
                    if (xs[i], ys[j]) not in left:
                        pending.add((i - 1, j))
                    if (xs[i + 1], ys[j]) not in left:
                        pending.add((i + 1, j))
                    if (ys[j], xs[i]) not in top:
                        pending.add((i, j - 1))
                    if (ys[j + 1], xs[i]) not in top:
                        pending.add((i, j + 1))
                seen.update(region)
                xmax = max(i for i, j in region) + 1
                ymax = max(j for i, j in region) + 1
                if closed and len(region) == (xmax - x) * (ymax - y):
                    cells.append((xs[x], ys[y], xs[xmax], ys[ymax]))
        if len(cells) >= 2:
            yield cells


def borderless(words, edge_limit, cell_limit):
    """Candidate columns need repeated left anchors after a visible gap on three lines."""
    rows = []
    for word in sorted(words, key=lambda w: w.bbox.top):
        if not rows or word.bbox.top - rows[-1][0].bbox.top > 2:
            rows.append([])
        rows[-1].append(word)
    anchors = defaultdict(set)
    for i, row in enumerate(rows):
        row.sort(key=lambda w: w.bbox.x0)
        for n, word in enumerate(row):
            if n == 0 or word.bbox.x0 - row[n-1].bbox.x1 >= 10:
                anchors[round(word.bbox.x0)].add(i)
    columns = sorted(x for x in anchors if len(anchors[x]) >= 3)
    if len(columns) < 2:
        return
    active = defaultdict(int)
    for x in columns:
        for i in anchors[x]:
            active[i] += 1
    selected = sorted(i for i in active if active[i] >= 2)
    if len(columns) + 2 * len(selected) > edge_limit:
        raise LegalReviewRequired('PDF table exceeds safe edge limit; inspect original')
    if len(columns) * len(selected) > cell_limit:
        raise LegalReviewRequired('PDF table exceeds safe cell limit; inspect original')
    if len(selected) < 3:
        return
    right = max(w.bbox.x1 for i in selected for w in rows[i])
    columns = [x for x in columns if x < right]
    if len(columns) < 2:
        return
    cells = []
    previous = None
    for i in selected:
        top = min(w.bbox.top for w in rows[i])
        bottom = max(w.bbox.bottom for w in rows[i])
        if previous is not None and (i != previous + 1 or top < cells[-1][3]):
            if len(cells) >= 3 * len(columns):
                yield cells
            cells = []
        cells.extend((start, top, end, bottom) for start, end in pairwise(columns + [right]))
        previous = i
    if len(cells) >= 3 * len(columns):
        yield cells
