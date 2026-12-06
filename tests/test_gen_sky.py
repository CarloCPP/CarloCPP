import datetime as dt
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import gen_sky as gs

TODAY = dt.date(2026, 12, 6)
STAR = 'fill="#b98b7a"'
LIGHT = 'fill="#e7b86a"'


class TestGenSky(unittest.TestCase):
    def test_moon_phase_known_dates(self):
        self.assertLess(gs.moon_phase(dt.date(2000, 1, 6)), 0.01)
        full = gs.moon_phase(dt.date(2000, 1, 21))
        self.assertTrue(0.45 < full < 0.55)

    def test_star_opacity_monotonic_and_capped(self):
        vals = [gs.star_opacity(c) for c in range(0, 8)]
        self.assertEqual(vals, sorted(vals))
        self.assertEqual(gs.star_opacity(5), gs.star_opacity(50))

    def test_svg_has_no_text_or_names(self):
        svg = gs.build_svg([0, 1, 4, 0, 2], 3, TODAY, 0)
        self.assertNotIn("<text", svg)
        self.assertNotIn("@", svg)
        self.assertEqual(svg.count(LIGHT), 3)

    def test_lights_capped(self):
        svg = gs.build_svg([1], 999, TODAY, 12)
        self.assertEqual(svg.count(LIGHT), gs.MAX_LIGHTS)

    def test_palette_covers_every_hour(self):
        for h in range(24):
            self.assertEqual(len(gs.palette(h)), 2)


class TestStarBand(unittest.TestCase):
    def test_only_active_days_are_drawn(self):
        svg = gs.build_svg([0, 1, 4, 0, 2, 0, 0], 0, TODAY, 12)
        self.assertEqual(svg.count(STAR), 3)
        self.assertEqual(gs.build_svg([0] * 365, 0, TODAY, 12).count(STAR), 0)

    def test_position_is_stable_for_a_day(self):
        d = dt.date(2026, 11, 20)
        self.assertEqual(gs.star_pos(d, TODAY), gs.star_pos(d, TODAY))

    def test_timeline_runs_oldest_left_newest_right(self):
        old = gs.star_pos(TODAY - dt.timedelta(days=200), TODAY)[0]
        mid = gs.star_pos(TODAY - dt.timedelta(days=60), TODAY)[0]
        new = gs.star_pos(TODAY, TODAY)[0]
        self.assertLess(old, mid)
        self.assertLess(mid, new)

    def test_same_week_shares_a_column(self):
        # Sunday 2026-12-06 and Monday 2026-12-07 are in the same Sun-first week
        a = gs.star_pos(dt.date(2026, 12, 6), dt.date(2026, 12, 7))[0]
        b = gs.star_pos(dt.date(2026, 12, 7), dt.date(2026, 12, 7))[0]
        self.assertLess(abs(a - b), 4)

    def test_365_days_in_bounds_and_clear_of_moon(self):
        for i in range(365):
            x, y = gs.star_pos(TODAY - dt.timedelta(days=i), TODAY)
            self.assertGreater(((x - gs.MOON_X) ** 2 + (y - gs.MOON_Y) ** 2) ** 0.5, 40)
            self.assertTrue(20 < x < gs.W and 0 < y < 130)


class TestRooftops(unittest.TestCase):
    def test_light_slots_unique_and_centre_first(self):
        slots = gs.light_slots(gs.MAX_LIGHTS)
        self.assertEqual(len(slots), len(set(slots)))
        first = gs.light_slots(2)
        self.assertTrue(all(h in (3, 4) for h, _ in first))

    def test_windows_sit_inside_the_canvas(self):
        svg = gs.build_svg([1], gs.MAX_LIGHTS, TODAY, 12)
        for x, y in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="6"', svg):
            self.assertTrue(0 < float(x) < gs.W - 6 and 0 < float(y) < gs.H)


if __name__ == "__main__":
    unittest.main()
