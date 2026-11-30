"""搜尋頁面產生器與檢查器的單元測試。

在 repo 根目錄跑：python -m unittest discover -s tools/tests -v   （或 python -m pytest tools/tests）
不會寫入 docs/：需要內容檔的測試都在暫存資料夾裡做。"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))

import check_guides as cg  # noqa: E402
import guides  # noqa: E402
from guides import GuideError  # noqa: E402

SAMPLE = json.loads((guides.CONTENT / "dongzhi-2026.json").read_text(encoding="utf-8"))
RULES = cg.load_rules()


def has_lunar():
    return cg.lunar_module() is not None


class WordRules(unittest.TestCase):
    def test_strict_words_blocked_even_when_negated(self):
        self.assertTrue(cg.word_issues("我們不收香油錢", RULES))
        self.assertTrue(cg.word_issues("隨喜即可", RULES))

    def test_claim_blocked(self):
        self.assertTrue(cg.word_issues("點了燈保證平安", RULES))
        self.assertTrue(cg.word_issues("這間廟很靈驗", RULES))
        self.assertTrue(cg.word_issues("付費會比較順", RULES))

    def test_negated_claim_allowed(self):
        self.assertEqual(cg.word_issues("線上服務不保證結果", RULES), [])
        self.assertEqual(cg.word_issues("求的是心安，並不能保證結果", RULES), [])
        self.assertEqual(cg.word_issues("下籤不一定會不好", RULES), [])

    def test_negation_does_not_cross_punctuation(self):
        self.assertTrue(cg.word_issues("不用擔心，保證有效", RULES))

    def test_allow_phrases(self):
        rules = dict(RULES, allow_phrases=["品質保證標章"])
        self.assertEqual(cg.word_issues("金紙包裝上的品質保證標章", rules), [])
        self.assertTrue(cg.word_issues("金紙包裝上的品質保證標章，保證有效", rules))


class Similarity(unittest.TestCase):
    def test_identical_and_different(self):
        a = cg.shingles("冬至是二十四節氣之一，北半球白天最短、夜晚最長的一天")
        j, c = cg.similarity(a, a)
        self.assertEqual((j, c), (1.0, 1.0))
        b = cg.shingles("擲筊是把一對筊杯擲在地上，看落地的正反來請示神明")
        j, c = cg.similarity(a, b)
        self.assertLess(j, cg.JACCARD_MAX)

    def test_real_pages_are_far_apart(self):
        pages = guides.load_all()
        sh = [cg.shingles(cg.page_text(p)) for p in pages]
        for i in range(len(sh)):
            for k in range(i + 1, len(sh)):
                j, c = cg.similarity(sh[i], sh[k])
                self.assertLess(j, cg.JACCARD_MAX)
                self.assertLess(c, cg.CONTAIN_MAX)


class Tokens(unittest.TestCase):
    def page(self, **dates):
        return {"dates": dates}

    def test_date_formats_and_spacing(self):
        p = self.page(x={"date": "2027-01-31", "festival": "sending_gods"})
        self.assertEqual(guides.expand_tokens("送神在{{date:x}}", p), "送神在 2027 年 1 月 31 日（星期日）")
        self.assertEqual(guides.expand_tokens("{{date:x:md}}", p), "1 月 31 日")
        self.assertEqual(guides.expand_tokens("{{date:x:lunar}}", p), "農曆十二月廿四")

    def test_festival_and_deity_from_snapshot(self):
        self.assertEqual(guides.expand_tokens("{{festival:lantern_festival:lunar}}", {}), "農曆正月十五")
        self.assertEqual(guides.expand_tokens("{{festival:new_year_eve:lunar}}", {}), "農曆十二月最後一天")
        self.assertEqual(guides.expand_tokens("{{deity:mazu}}", {}), "媽祖")

    def test_unknown_refs_raise(self):
        for t in ["{{deity:nobody}}", "{{festival:nothing}}", "{{date:missing}}", "{{festival:winter_solstice:lunar}}",
                  "{{weird:x}}", "{{deity:mazu"]:
            with self.subTest(t=t), self.assertRaises(GuideError):
                guides.expand_tokens(t, {})

    def test_qian_block_from_snapshot(self):
        out = guides.block_html({"qian": 1}, {})
        self.assertIn("第 1 籤（甲子）", out)
        self.assertIn("<p>日出便見風雲散</p>", out)
        self.assertIn("底本", out)
        with self.assertRaises(GuideError):
            guides.block_html({"qian": 61}, {})

    def test_links(self):
        self.assertEqual(guides.link_href("features.html#qian"), "../features.html#qian")
        self.assertEqual(guides.link_href("guide/zhijiao.html"), "zhijiao.html")
        for bad in ["/features.html", "../x.html", "javascript:alert(1)", "http://example.com"]:
            with self.subTest(bad=bad), self.assertRaises(GuideError):
                guides.link_href(bad)


class Liff(unittest.TestCase):
    def test_url_and_src(self):
        self.assertEqual(guides.liff_url("qian", "seo-qiuqian"),
                         "https://liff.line.me/2012597121-c6z2s0jI?scene=qian&src=seo-qiuqian")
        for bad in ["seo-冬至", "seo qiuqian", "x" * 41, ""]:
            with self.subTest(bad=bad), self.assertRaises(GuideError):
                guides.liff_url("qian", bad)

    def test_every_page_src_is_valid(self):
        for p in guides.load_all():
            self.assertRegex(guides.src_of(p["slug"]), r"^seo-[A-Za-z0-9_-]{1,36}$")
            self.assertIn(p["cta"]["scene"], guides.SCENES)


class Dates(unittest.TestCase):
    @unittest.skipUnless(has_lunar(), "沒有安裝 lunar_python")
    def test_correct_dates_pass(self):
        p = {"dates": {"a": {"date": "2027-01-31", "festival": "sending_gods"},
                       "b": {"date": "2027-02-09", "lunar": [1, 4]},
                       "c": {"date": "2026-12-22", "festival": "winter_solstice"},
                       "d": {"date": "2027-02-05", "festival": "new_year_eve"}}}
        self.assertEqual(cg.check_dates(p, cg.lunar_module(), guides.facts()), [])

    @unittest.skipUnless(has_lunar(), "沒有安裝 lunar_python")
    def test_wrong_dates_fail(self):
        fx = guides.facts()
        for ent in [{"date": "2027-02-01", "festival": "sending_gods"},
                    {"date": "2027-02-10", "lunar": [1, 4]},
                    {"date": "2026-12-21", "festival": "winter_solstice"},
                    {"date": "2027-02-04", "festival": "new_year_eve"}]:
            with self.subTest(ent=ent):
                self.assertTrue(cg.check_dates({"dates": {"x": ent}}, cg.lunar_module(), fx))

    def test_without_lunar_python_skips(self):
        p = {"dates": {"x": {"date": "2027-02-01", "festival": "sending_gods"}}}
        self.assertEqual(cg.check_dates(p, None, guides.facts()), [])

    def test_bad_format(self):
        self.assertTrue(cg.check_dates({"dates": {"x": {"date": "2027/02/01"}}}, None, guides.facts()))
        self.assertTrue(cg.check_dates({"dates": {"x": {"date": "2027-02-01", "lunar": [13, 1]}}}, None, guides.facts()))


class CheckPage(unittest.TestCase):
    def check(self, page):
        page = copy.deepcopy(page)
        page.setdefault("_file", page["slug"] + ".json")
        return cg.check_page(page, slugs={p["slug"] for p in guides.load_all()} | {page["slug"]}, rules=RULES,
                             Solar=cg.lunar_module(), fx=guides.facts())[0]

    def test_sample_passes(self):
        self.assertEqual(self.check(SAMPLE), [])

    def test_raw_dates_and_poems_rejected(self):
        for text in ["冬至在 12 月 22 日", "2026 年 12 月 22 日", "送神在 1/31", "接神在正月初四", "籤上寫著日出便見風雲散"]:
            with self.subTest(text=text):
                p = copy.deepcopy(SAMPLE)
                p["sections"][0]["blocks"].append(text)
                self.assertTrue(self.check(p))

    def test_short_and_missing(self):
        p = copy.deepcopy(SAMPLE)
        p["intro"] = "太短了"
        self.assertTrue(any("導言" in e for e in self.check(p)))
        p = copy.deepcopy(SAMPLE)
        p["sections"] = p["sections"][:1]
        self.assertTrue(self.check(p))
        p = copy.deepcopy(SAMPLE)
        p["faq"] = p["faq"][:2]
        self.assertTrue(self.check(p))

    def test_bad_links_and_scene(self):
        p = copy.deepcopy(SAMPLE)
        p["sections"][0]["blocks"].append("看[這裡](nothing.html)")
        self.assertTrue(any("nothing.html" in e for e in self.check(p)))
        p = copy.deepcopy(SAMPLE)
        p["related"] = ["no-such-page"]
        self.assertTrue(self.check(p))
        p = copy.deepcopy(SAMPLE)
        p["cta"]["scene"] = "gold_furnace"
        self.assertTrue(self.check(p))

    def test_claim_in_faq_rejected(self):
        p = copy.deepcopy(SAMPLE)
        p["faq"][0]["a"] = "拜了保證平安。"
        self.assertTrue(any("保證" in e for e in self.check(p)))


class Load(unittest.TestCase):
    def write(self, folder, name, page):
        (Path(folder) / name).write_text(json.dumps(page, ensure_ascii=False), encoding="utf-8")

    def test_structure_errors(self):
        with tempfile.TemporaryDirectory() as d:
            p = copy.deepcopy(SAMPLE)
            self.write(d, "other-name.json", p)
            with self.assertRaises(GuideError):
                guides.load(Path(d) / "other-name.json")
            p2 = dict(p, slug="Bad_Slug")
            self.write(d, "Bad_Slug.json", p2)
            with self.assertRaises(GuideError):
                guides.load(Path(d) / "Bad_Slug.json")
            p3 = {k: v for k, v in p.items() if k != "intro"}
            self.write(d, "dongzhi-2026.json", p3)
            with self.assertRaises(GuideError):
                guides.load(Path(d) / "dongzhi-2026.json")
            long = "a" * 37
            self.write(d, long + ".json", dict(p, slug=long))
            with self.assertRaises(GuideError):
                guides.load(Path(d) / (long + ".json"))

    def test_near_duplicate_page_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "dongzhi-2026.json", SAMPLE)
            dup = copy.deepcopy(SAMPLE)
            dup["slug"] = "dongzhi-copy"
            dup["title"] = "冬至拜拜另一篇"
            dup["related"] = []
            self.write(d, "dongzhi-copy.json", dup)
            errors, _, _ = cg.run(Path(d), check_output=False)
            self.assertTrue(any("太像" in e for es in errors.values() for e in es))

    def test_real_content_passes(self):
        errors, _, _ = cg.run(check_output=False)
        self.assertEqual(errors, {})


class Render(unittest.TestCase):
    def test_page_markup(self):
        pages = guides.load_all()
        page = next(p for p in pages if p["slug"] == "qiuqian")
        out = guides.render_page(page, pages)
        self.assertNotRegex(out, r'(href|src|srcset)="/')
        self.assertIn('href="../site.css"', out)
        self.assertIn('<link rel="canonical" href="https://triplehai.com/temple/guide/qiuqian.html">', out)
        self.assertIn("scene=qian&amp;src=seo-qiuqian", out)
        self.assertIn('data-cta="guide-top"', out)
        self.assertIn('"@type":"Article"', out)
        self.assertIn('"@type":"BreadcrumbList"', out)
        self.assertNotIn("FAQPage", out)
        self.assertIn("艾鐸有限公司", out)
        self.assertIn('href="../plans.html"', out)
        # 主按鈕在第一屏：在導言之後、第一個 h2 之前
        btn = out.index('href="https://liff.line.me/')
        self.assertLess(out.index('class="lead"'), btn)
        self.assertLess(btn, out.index("<h2"))

    def test_built_output_is_current(self):
        pages = guides.load_all()
        for p in pages:
            f = guides.DOCS / "guide" / f"{p['slug']}.html"
            if f.exists():
                self.assertEqual(f.read_text(encoding="utf-8"), guides.render_page(p, pages), p["slug"])


if __name__ == "__main__":
    unittest.main()
