"""Tests for validate_topic_tree.py R2 (no-ellipsis) — kanban harvest 2026-11-30.

R2 used to carry the bare literal "略", which false-positived on ordinary
Chinese words (策略/战略/忽略...). The official workaround in AGENTS-GUIDE
told users to avoid such words; this is the proper fix. The rule now matches
(1) literal markers, (2) omission phrases built around 略, (3) 略 standing
alone (no CJK on either side). Both directions are pinned here: words that
must pass, truncation markers that must still be caught.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import validate_topic_tree as vtt


# Ordinary words containing 略 — must NOT be flagged.
PASS_WORDS = [
    "策略组", "战略", "方略", "谋略", "侵略", "粗略", "简略", "大略",
    "领略", "忽略", "韬略", "雄才大略", "长期战略规划", "省市级",
    "略阳县", "省略号", "省略号在中文里是标点",
    "第三步略过，直接看第四步",   # 略过 as ordinary verb (R2/L2' finding)
]

# Truncation / omission markers — must still be flagged.
HIT_LINES = [
    "……（略）……", "此处略", "下略", "内容略", "从略", "略", "（后略）",
    "此处略去三百字", "中间从略", "略去无关部分", "余下从略",
    "此处省略", "以上省略", "……", "...", "前文已述,后略", "同上,略",
    "内容如下（略）", "步骤 3-5 略", "第3-5步略", "中间两步略",
    "Step 2 omitted", "abbreviated", "omit",
]


class TestR2PassWords(unittest.TestCase):
    def test_ordinary_words_pass(self):
        for w in PASS_WORDS:
            with self.subTest(word=w):
                self.assertEqual(vtt.check_r2_no_ellipsis(w), [])

    def test_sentence_with_policy_words_passes(self):
        line = "- round_01: Surge 策略组配置完成，战略不变，忽略无关项。"
        self.assertEqual(vtt.check_r2_no_ellipsis(line), [])

    def test_pattern_list_has_no_bare_lue(self):
        self.assertNotIn("略", vtt.ELLIPSIS_PATTERNS)

    def test_shenglue_but_not_shengluehao(self):
        # "省略" is a truncation marker; "省略号" is the ordinary word for
        # the ellipsis punctuation and must pass (adversarial finding R1/L2).
        self.assertTrue(vtt.check_r2_no_ellipsis("中间步骤省略"))
        self.assertEqual(vtt.check_r2_no_ellipsis("省略号"), [])


class TestR2StillCatchesOmission(unittest.TestCase):
    def test_omission_markers_hit(self):
        for s in HIT_LINES:
            with self.subTest(marker=s):
                self.assertTrue(vtt.check_r2_no_ellipsis(s), f"R2 missed: {s!r}")

    def test_reports_line_number(self):
        content = "line one\nline two\n此处略\nline four"
        errs = vtt.check_r2_no_ellipsis(content)
        self.assertTrue(any("line 3" in e for e in errs), errs)

    def test_message_names_the_marker(self):
        errs = vtt.check_r2_no_ellipsis("步骤 3-5 略")
        self.assertTrue(any("standalone 略" in e for e in errs), errs)
        errs = vtt.check_r2_no_ellipsis("...")

        self.assertTrue(any("'...'" in e for e in errs), errs)


class TestR2ThroughValidate(unittest.TestCase):
    """End-to-end through main(): the kanban case must validate, omission must not."""

    TREE = (
        "---\nid: T-1\ntitle: t\nstatus: active\n"
        "last_active: 2026-11-30\nlast_updated: 2026-11-30\n---\n\n"
        "# Discussion Topics\n\n"
        "## A. 测试话题 [in_progress]\n\n"
        "Context: {body}\n\n"
        "## Topic Index\n\n"
        "- A. 测试话题 [in_progress]\n\n\n"
        "**Last Updated**: 2026-11-30\n"
    )

    def _validate(self, body):
        import io
        import contextlib
        import os
        import tempfile
        tree = self.TREE.format(body=body)
        d = tempfile.mkdtemp()
        po, pn = os.path.join(d, "o.md"), os.path.join(d, "n.md")
        Path(po).write_text(tree, encoding="utf-8")
        Path(pn).write_text(tree, encoding="utf-8")
        buf = io.StringIO()
        argv = sys.argv
        sys.argv = ["validate_topic_tree.py", "validate", "--old", po, "--new", pn]
        try:
            with contextlib.redirect_stdout(buf):
                with self.assertRaises(SystemExit) as cm:
                    vtt.main()
        finally:
            sys.argv = argv
        return cm.exception.code, buf.getvalue()

    def test_policy_word_tree_is_valid(self):
        rc, out = self._validate("Surge 策略组配置，战略不变。")
        self.assertNotIn("R2 violation", out, out)
        self.assertEqual(rc, 0, out)

    def test_omission_tree_is_rejected(self):
        rc, out = self._validate("前文已述，后略。")
        self.assertIn("R2 violation", out, out)
        self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main()
