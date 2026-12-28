import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import impossible_travel as m

def row(t, u, loc, **k):
    return dict(time=t, user=u, ip="192.0.2.1", location=loc, **k)

class T(unittest.TestCase):
    def test_haversine_london_paris(self):
        d = m.haversine_km(m.CITIES["london"], m.CITIES["paris"])
        self.assertTrue(330 < d < 360)
    def test_flag_fast(self):
        f, s = m.analyse([row("2026-01-05T08:00:00Z", "a", "Toronto"), row("2026-01-05T09:00:00Z", "a", "Lagos")])
        self.assertEqual(len(f), 1); self.assertEqual(s, 0)
    def test_plausible_flight_not_flagged(self):
        f, _ = m.analyse([row("2026-01-05T12:00:00Z", "b", "London"), row("2026-01-06T02:00:00Z", "b", "Singapore")])
        self.assertEqual(f, [])  # ~10,850 km in 14 h = about 775 km/h, under the 800 limit
    def test_same_city_not_flagged(self):
        f, _ = m.analyse([row("2026-01-05T10:00:00Z", "c", "Toronto"), row("2026-01-05T10:20:00Z", "c", "Toronto")])
        self.assertEqual(f, [])
    def test_unknown_place_skipped_not_guessed(self):
        f, s = m.analyse([row("2026-01-05T10:00:00Z", "d", "Atlantis")])
        self.assertEqual((f, s), ([], 1))
    def test_lat_lon_override(self):
        f, _ = m.analyse([row("2026-01-05T08:00:00Z", "e", "x", lat="43.65", lon="-79.38"),
                          row("2026-01-05T08:05:00Z", "e", "y", lat="51.51", lon="-0.13")])
        self.assertEqual(len(f), 1)
    def test_sorted_by_time_per_user(self):
        f, _ = m.analyse([row("2026-01-05T09:00:00Z", "a", "Lagos"), row("2026-01-05T08:00:00Z", "a", "Toronto")])
        self.assertEqual(f[0]["from_location"], "Toronto")
    def test_users_not_mixed(self):
        f, _ = m.analyse([row("2026-01-05T08:00:00Z", "a", "Toronto"), row("2026-01-05T08:10:00Z", "b", "Lagos")])
        self.assertEqual(f, [])
    def test_eight_hours_london_singapore_flagged(self):
        f, _ = m.analyse([row("2026-01-05T12:00:00Z", "b", "London"), row("2026-01-05T20:00:00Z", "b", "Singapore")])
        self.assertEqual(len(f), 1)
    def test_threshold_configurable(self):
        f, _ = m.analyse([row("2026-01-05T12:00:00Z", "b", "London"), row("2026-01-05T20:00:00Z", "b", "Singapore")], max_kmh=2000)
        self.assertEqual(f, [])
    def test_identical_time_is_instant(self):
        f, _ = m.analyse([row("2026-01-05T08:00:00Z", "a", "Toronto"), row("2026-01-05T08:00:00Z", "a", "Lagos")])
        self.assertIsNone(f[0]["kmh"])
    def test_naive_time_treated_as_utc(self):
        f, _ = m.analyse([row("2026-01-05T08:00:00", "a", "Toronto"), row("2026-01-05T08:30:00Z", "a", "Lagos")])
        self.assertEqual(len(f), 1)
    def test_sample_cli(self):
        p = os.path.join(os.path.dirname(__file__), "samples", "signins.sample.csv")
        self.assertEqual(m.main([p]), 1)

if __name__ == "__main__":
    unittest.main()
