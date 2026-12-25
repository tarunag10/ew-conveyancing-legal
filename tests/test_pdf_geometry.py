"""Geometry heuristics for PDF table candidates."""
from collections import namedtuple
import unittest

from conveyancing_skill.engine import LegalReviewRequired
from conveyancing_skill._pdf_geometry import _components, _segments, _walls, borderless, ruled

Bbox = namedtuple('Bbox', 'top bottom x0 x1')
Word = namedtuple('Word', 'bbox')


def grid_edges(xs, ys):
    return [(xs[0], y, xs[-1], y) for y in ys] + [(x, ys[0], x, ys[-1]) for x in xs]


class PdfGeometryTests(unittest.TestCase):
    def test_segments_snaps_near_coincident_and_joins_runs(self):
        lines = [(10, 0, 100), (10, 100, 200), (11, 0, 50), (50, 0, 10)]
        self.assertEqual(_segments(lines), [(10, 0, 200), (50, 0, 10)])
        self.assertEqual(_segments([]), [])

    def test_walls_marks_only_borders_within_cuts(self):
        lines = [(10, 0, 100), (20, 0, 100)]
        self.assertEqual(_walls(lines, [0, 50, 100]), {(10, 0), (10, 50), (20, 0), (20, 50)})
        self.assertEqual(_walls([(10, 0, 10)], [0, 50, 100]), set())

    def test_components_separate_disjoint_schedules(self):
        left = grid_edges([0, 10, 20], [0, 10, 20])
        right = grid_edges([100, 110, 120], [0, 10, 20])
        components = list(_components(left + right))
        self.assertEqual(len(components), 2)
        for horizontal, vertical in components:
            self.assertEqual(len(horizontal), 3)
            self.assertEqual(len(vertical), 3)
        self.assertEqual(list(_components([(0, 0, 10, 0)])), [])

    def test_ruled_returns_each_closed_tile(self):
        edges = grid_edges([0, 10, 20], [0, 10, 20])
        cells = list(ruled(edges, 10))
        self.assertEqual(len(cells), 1)
        self.assertEqual(len(cells[0]), 4)
        self.assertIn((0, 0, 10, 10), cells[0])
        self.assertIn((10, 10, 20, 20), cells[0])

    def test_ruled_merges_tiles_across_missing_internal_rule(self):
        # Three columns, two rows; the middle vertical rule is missing from the lower row.
        horizontal = [(0, y, 30, y) for y in (0, 10, 20)]
        vertical = [(x, y, x, y + 10) for x in (0, 10, 20, 30) for y in (0, 10)
                    if (x, y) != (20, 10)]
        cells = list(ruled(horizontal + vertical, 10))
        self.assertEqual(len(cells), 1)
        self.assertEqual(len(cells[0]), 5)
        self.assertIn((10, 10, 30, 20), cells[0])

    def test_ruled_rejects_oversized_grid(self):
        edges = grid_edges([0, 10, 20], [0, 10, 20])
        with self.assertRaises(LegalReviewRequired):
            list(ruled(edges, 3))

    def test_borderless_requires_repeated_anchors(self):
        def rows(count):
            words = []
            for row in range(count):
                top = row * 10
                words.extend([
                    Word(Bbox(top, top + 5, 0, 10)),
                    Word(Bbox(top, top + 5, 100, 110)),
                ])
            return words
        self.assertEqual(list(borderless(rows(2), 100, 100)), [])

    def test_borderless_yields_candidate_cells(self):
        words = []
        for row in range(5):
            top = row * 10
            words.extend([
                Word(Bbox(top, top + 5, 0, 10)),
                Word(Bbox(top, top + 5, 100, 110)),
                Word(Bbox(top, top + 5, 200, 210)),
            ])
        table = list(borderless(words, 100, 100))
        self.assertEqual(len(table), 1)
        self.assertTrue(table[0])
        self.assertEqual(len(table[0]), 15)

    def test_borderless_edge_and_cell_limits(self):
        words = [Word(Bbox(row * 10, row * 10 + 5, x, x + 10))
                 for row in range(5) for x in (0, 100, 200)]
        with self.assertRaises(LegalReviewRequired):
            list(borderless(words, 5, 100))
        with self.assertRaises(LegalReviewRequired):
            list(borderless(words, 100, 5))


if __name__ == '__main__':
    unittest.main()
