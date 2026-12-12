import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from fetch import resolver  # noqa: E402  (downloads the recorded sources on first use)

from jpmuni import check_digit  # noqa: E402

R = resolver()


def codes(q):
    return [c["lg_code"] for c in R.resolve(q)["candidates"]]


class TestResolve(unittest.TestCase):
    def test_variants_of_one_city(self):
        for q in ["宇部市", "宇部", "山口県宇部市", "山口県 宇部市", "うべし", "ウベシ", "ウベ",
                  "Ube", "Ube City", "UBE-SHI", "Ube-shi", "Ube, Yamaguchi", "Yamaguchi-ken Ube",
                  "352021", "35202", "３５２０２１"]:
            with self.subTest(q=q):
                self.assertEqual(codes(q), ["352021"])

    def test_ambiguous_names_return_all(self):
        self.assertEqual(codes("府中市"), ["132063", "342084"])
        self.assertEqual(codes("泊村"), ["014036", "016969"])
        self.assertEqual(len(codes("美里町")), 3)
        self.assertEqual(codes("熊本県美里町"), ["433489"])
        self.assertEqual(codes("Misato-machi Kumamoto"), ["433489"])
        self.assertEqual(R.resolve("府中市")["status"], "ambiguous")

    def test_prefecture(self):
        self.assertEqual(codes("山口県"), ["350001"])
        self.assertEqual(codes("35"), ["350001"])
        self.assertEqual(codes("Yamaguchi-ken"), ["350001"])
        self.assertEqual(codes("山口"), ["350001", "352039"])  # prefecture or city
        self.assertEqual(codes("Yamaguchi City"), ["352039"])

    def test_wards(self):
        self.assertEqual(codes("札幌市中央区"), ["011011"])
        self.assertEqual(codes("Sapporo Chuo-ku"), ["011011"])
        self.assertGreater(len(codes("中央区")), 5)

    def test_romaji_variants(self):
        self.assertEqual(codes("Gotemba"), codes("Gotenba"))
        self.assertEqual(codes("Ōita City"), ["442011"])
        self.assertEqual(codes("Higashi-Hiroshima"), ["342122"])

    def test_former_names(self):
        r = R.resolve("徳地町")
        self.assertEqual([c["lg_code"] for c in r["candidates"]], ["352039"])
        f = r["candidates"][0]["former"][0]
        self.assertEqual((f["name"], f["ceased_on"], f["event"]), ("徳地町", "2005-10-01", "merger"))
        self.assertEqual(codes("35381"), ["352039"])          # former code
        self.assertEqual(codes("篠山市"), ["282219"])         # renamed to 丹波篠山市
        self.assertEqual(codes("浦和市"), ["111007"])         # さいたま市, then designated city
        self.assertEqual(codes("長野県山口村"), ["212067"])   # moved across prefectures
        self.assertEqual(codes("茨城県大野村"), ["082228"])   # several changes on one day
        self.assertEqual(codes("上九一色村"), ["192015", "194301"])  # split between two
        self.assertEqual(codes("浜松市中区"), ["221384"])     # ward reorganization 2024

    def test_current_name_wins_over_former(self):
        self.assertNotIn("former", R.resolve("萩市")["candidates"][0])

    def test_history_meta(self):
        h = R.resolve("山口市")["candidates"][0]["history"]
        self.assertIn("徳地町", h[0]["from"])

    def test_not_found(self):
        self.assertEqual(R.resolve("存在しない市")["status"], "not_found")

    def test_check_digit(self):
        self.assertEqual(check_digit("35202"), "1")
        self.assertEqual(check_digit("13206"), "3")

    def test_every_former_has_successor(self):
        self.assertEqual([f.name for f in R.formers if f.successor is None], [])


if __name__ == "__main__":
    unittest.main()
