"""Tests for scripts/paper_audit.py and scripts/blind_pair.py.

Run from the skill folder: python3 -I -B tests/test_scripts.py
Each test writes its own files to a temporary folder. Nothing outside it is touched.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
AUDIT = SKILL / "scripts" / "paper_audit.py"
BLIND = SKILL / "scripts" / "blind_pair.py"
LOGGER = SKILL / "scripts" / "log_decision.py"

blind_spec = importlib.util.spec_from_file_location("blind_pair", BLIND)
blind_pair = importlib.util.module_from_spec(blind_spec)
blind_spec.loader.exec_module(blind_pair)
spec = importlib.util.spec_from_file_location("paper_audit", AUDIT)
paper_audit = importlib.util.module_from_spec(spec)
sys.modules["paper_audit"] = paper_audit
spec.loader.exec_module(paper_audit)


def run(script: Path, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(script), *args],
        cwd=cwd, capture_output=True, text=True, timeout=60,
    )


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
        return path

    def doc(self, name: str, text: str) -> paper_audit.Doc:
        path = self.write(name, text)
        return paper_audit.load_doc(path, name)

    def tokens(self, doc: paper_audit.Doc) -> list[str]:
        return [n.token for n in paper_audit.extract_numbers(doc)]


class NumberExtraction(Base):
    def test_skips_preamble_comments_and_layout(self) -> None:
        doc = self.doc("a.tex", r"""
            \documentclass[12pt]{article}
            \usepackage{graphicx}
            \begin{document}
            We report 84.7\% AUC. % 99.9 is an old number
            \vspace{2mm}\label{sec:3}\cite{he2016deep}
            \includegraphics[width=0.5\linewidth]{fig1.pdf}
            ResNet-50 and ViT-B/16 backbones, as in Table 2 and Fig.~3.
            \end{document}
            """)
        self.assertEqual(self.tokens(doc), ["84.7"])

    def test_table_cells_and_multicolumn_content(self) -> None:
        doc = self.doc("t.tex", r"""
            \begin{tabular}{lcc}
            Ours & 84.7 & 61.3 \\
            \multicolumn{2}{c}{Baseline} & 58.0 \\
            \cmidrule(lr){2-3}
            \end{tabular}
            """)
        self.assertEqual(self.tokens(doc), ["84.7", "61.3", "58.0"])

    def test_kinds_scientific_notation_and_suffixes(self) -> None:
        doc = self.doc("k.tex", r"""
            Gain of $-1.6$ and 84.7\% with lr $1 \times 10^{-4}$ or 3e-4, 1.5x faster, 25M parameters, 1,234 videos, in 2021.
            """)
        numbers = {n.token: n.kind for n in paper_audit.extract_numbers(doc)}
        self.assertEqual(numbers["-1.6"], "decimal")
        self.assertEqual(numbers["84.7"], "percent")
        self.assertIn(r"1 \times 10^{-4}", numbers)
        self.assertIn("3e-4", numbers)
        self.assertEqual(numbers["1.5x"], "decimal")
        self.assertEqual(numbers["25M"], "integer")
        self.assertEqual(numbers["1,234"], "integer")
        self.assertEqual(numbers["2021"], "year")

    def test_markdown_skips_list_numbers_urls_and_code(self) -> None:
        doc = self.doc("m.md", """
            ## 3. Method
            1. We report 61.3 AP.
            See https://arxiv.org/abs/2106.12345 for details.
            ```
            lr = 0.001
            ```
            """)
        self.assertEqual(self.tokens(doc), ["61.3"])

    def test_source_matching_rounds_and_converts_percent(self) -> None:
        self.write("main.tex", r"AUC 84.2\% and 84.7\% and AP 61.3 and 0.582 and lr $1 \times 10^{-4}$." + "\n")
        self.write("results.csv", "method,auc,ap\nours,0.8424,61.31\nbase,58.2,0.5\nlr,1e-4,0\n")
        doc = paper_audit.load_doc(self.dir / "main.tex", "main.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "results.csv")])
        status = {i.message.split(" ")[0]: i.level for i in items}
        self.assertEqual(status["84.2"], "info")
        self.assertEqual(status["84.7"], "warning")
        self.assertEqual(status["61.3"], "info")
        self.assertEqual(status["0.582"], "info")
        self.assertEqual(status["1"], "info")

    def test_csv_seed_columns_and_name_suffixes_are_not_values(self) -> None:
        self.write("r.csv", "dataset,method,seed,acc,note\nNoisyFood-20,G2,3,74.6,75.8 ± 0.3\n")
        self.write("m.tex", "We used 3 random seeds on 20 classes and got 74.6, or 75.8 with spread 0.3.\n")
        doc = paper_audit.load_doc(self.dir / "m.tex", "m.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "r.csv")])
        status = {i.message.split(" ")[0]: i.level for i in items}
        self.assertEqual(status["3"], "warning", "a seed ID is not a result")
        self.assertEqual(status["20"], "warning", "the 20 in NoisyFood-20 is a name")
        self.assertEqual(status["74.6"], "info")
        self.assertEqual(status["75.8"], "info", "numbers inside a text cell still count")
        self.assertEqual(status["0.3"], "info")

    def test_csv_without_header_keeps_its_first_row(self) -> None:
        self.write("plain.csv", "71.2,70.8\n73.4,73.0\n")
        self.write("m.tex", "We report 71.2 and 73.0.\n")
        doc = paper_audit.load_doc(self.dir / "m.tex", "m.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "plain.csv")])
        status = {i.message.split(" ")[0]: i.level for i in items}
        self.assertEqual(status["71.2"], "info")
        self.assertEqual(status["73.0"], "info")

    def test_aggregates_command(self) -> None:
        self.write("r.csv", "dataset,method,seed,acc\nD,A,1,70.0\nD,A,2,72.0\nD,B,1,75.0\n")
        self.write("plain.csv", "71.2,70.8\n73.4,73.0\n")
        result = run(AUDIT, "aggregates", "r.csv", "plain.csv", cwd=self.dir)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("| D | A | acc | 2 | 71 | 1.4142 |", result.stdout)
        self.assertIn("| D | B | acc | 1 | 75 | - |", result.stdout)
        self.assertIn("No groups", result.stdout)
        payload = json.loads(run(AUDIT, "aggregates", "r.csv", "--json", cwd=self.dir).stdout)
        self.assertEqual(payload[0]["groups"][0], {"group": {"dataset": "D", "method": "A"}, "column": "acc", "n": 2, "mean": "71", "sd": "1.4142"})
        self.assertEqual(run(AUDIT, "aggregates", "missing.csv", cwd=self.dir).returncode, 2)

    def test_missing_cells_are_skipped(self) -> None:
        self.write("r.csv", "dataset,method,seed,acc\nD,A,1,70.0\nD,A,2,nan\nD,A,3,72.0\nD,B,1,75.0\nD,B,2,76.0\n")
        self.write("m.tex", "A reaches 71.0 and B is 4.5 points higher.\n")
        doc = paper_audit.load_doc(self.dir / "m.tex", "m.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "r.csv")])
        found = {i.message.split(" ")[0]: i.message for i in items}
        self.assertIn("mean of acc over 2 rows [D, A]", found["71.0"])
        self.assertIn("mean acc [D, B] minus [D, A]", found["4.5"])

    def test_fraction_form_needs_two_decimals(self) -> None:
        self.write("acc.csv", "acc\n71.1\n")
        self.write("main.tex", "We train on 1 GPU and reach 0.711 accuracy, or 0.7 at worst.\n")
        doc = paper_audit.load_doc(self.dir / "main.tex", "main.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "acc.csv")])
        status = {i.message.split(" ")[0]: i.level for i in items}
        self.assertEqual(status["0.711"], "info")
        self.assertEqual(status["0.7"], "warning", "one decimal is too coarse to stand for 71.1%")
        self.assertEqual(status["1"], "warning", "71.1 must not match the integer 1 through 0.711")

    def test_ambiguous_match_lists_every_candidate(self) -> None:
        self.write("g.csv", "method,run,x\nA,1,1.0\nA,2,1.2\nB,1,2.0\nB,2,2.2\nC,1,3.0\nC,2,3.2\n")
        self.write("main.tex", "The gain is 1.0 points.\n")
        doc = paper_audit.load_doc(self.dir / "main.tex", "main.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "g.csv")])
        message = items[0].message
        self.assertIn("mean x [B] minus [A]", message)
        self.assertIn("mean x [C] minus [B]", message)

    def test_group_means_spreads_and_differences(self) -> None:
        rows = ["dataset,method,seed,acc"]
        rows += [f"D,Base,{s},{v}" for s, v in enumerate([70.8, 71.2, 71.5, 70.9, 71.1], 1)]
        rows += [f"D,Ours,{s},{v}" for s, v in enumerate([75.9, 75.4, 76.2, 75.6, 76.0], 1)]
        self.write("runs.csv", "\n".join(rows) + "\n")
        self.write("main.tex", "Ours 75.8 $\\pm$ 0.3 beats Base by 4.7 points; best seed 76.2; typo 75.3. Index $G_{k+1}$.\n")
        doc = paper_audit.load_doc(self.dir / "main.tex", "main.tex")
        items, _ = paper_audit.check_numbers([doc], [str(self.dir / "runs.csv")])
        found = {i.message.split(" ")[0]: i.message for i in items}
        self.assertIn("mean of acc over 5 rows [D, Ours]", found["75.8"])
        self.assertIn("sample std of acc", found["0.3"])
        self.assertIn("mean acc [D, Ours] minus [D, Base]", found["4.7"])
        self.assertIn("runs.csv:9 (76.2)", found["76.2"])
        self.assertNotIn("mean of", found["76.2"])
        self.assertIn("not found", found["75.3"])
        self.assertNotIn("1", found, "a subscript index is not a reported value")


    def statuses(
        self, tex: str, *sources: str, by: list[str] | None = None, compare: list[str] | None = None
    ) -> dict[str, tuple[str, str]]:
        self.write("m.tex", tex)
        doc = paper_audit.load_doc(self.dir / "m.tex", "m.tex")
        items, self.source_warnings = paper_audit.check_numbers([doc], [str(self.dir / s) for s in sources], by, compare)
        return {i.message.split(" ")[0]: (i.level, i.message) for i in items}

    def test_sign_scale_and_unit(self) -> None:
        self.write("src.csv", "name,value\nlatency,4.7\ndrop,-2.5\nfrac,0.473\nparams,4700000\n")
        found = self.statuses(
            "Latency changes by -4.7 ms, or 470 ms. It drops by 2.5 points, which is -2.5. "
            "Accuracy is 47.3\\%. We use 4.7M parameters and 0.47M FLOPs.\n",
            "src.csv",
        )
        self.assertEqual(found["-4.7"][0], "warning")
        self.assertIn("sign differs: the sources have 4.7", found["-4.7"][1])
        self.assertIn("not found", found["470"][1], "x100 applies only to percents")
        self.assertEqual(found["2.5"][0], "info")
        self.assertIn("found as the size of a negative value", found["2.5"][1])
        self.assertEqual(found["-2.5"][0], "info")
        self.assertIn("found: ", found["-2.5"][1])
        self.assertIn("src.csv:3 (-2.5)", found["-2.5"][1])
        self.assertIn("found as a fraction ×100", found["47.3"][1])
        self.assertIn("found as 4700000", found["4.7M"][1])
        self.assertEqual(found["0.47M"][0], "warning")
        self.assertIn("unit not checked", found["0.47M"][1])

    def test_conversions_need_a_percent_or_a_fraction(self) -> None:
        self.write("a.csv", "name,value\na,47\nb,470\nd,-0.04\n")
        found = self.statuses("We see 0.47\\% and 4.70 and 0.0 here.\n", "a.csv")
        self.assertIn("not found", found["0.47"][1], "a percent of 0.47 is not 47")
        self.assertIn("not found", found["4.70"][1], "470 is not a percent")
        self.assertEqual(found["0.0"][0], "info", "-0.04 rounds to 0.0 without a sign")
        self.write("b.csv", "name,value\nc,4.7\nf,0.473\n")
        found = self.statuses("A 470\\% rise. A table cell 47.3 under (\\%).\n", "b.csv")
        self.assertIn("not found", found["470"][1], "4.7 is not a fraction")
        self.assertEqual(found["47.3"][0], "warning", "nothing in the text says this 47.3 is a percent")
        self.assertIn("found as a fraction ×100, but the text does not mark it as a percent", found["47.3"][1])
        found = self.statuses("Accuracy is 47.3\\% here.\n", "b.csv")
        self.assertEqual(found["47.3"][0], "info")
        self.assertIn("found as a fraction ×100:", found["47.3"][1])

    def test_signed_differences_from_tables(self) -> None:
        self.write("r.csv", "method,seed,acc\nA,1,70\nA,2,71\nB,1,75\nB,2,75.4\n")
        found = self.statuses(
            "B is 4.7 points above A (0.42 per seed, se 0.30), so A minus B is -4.7, not +4.7 or -2.3.\n", "r.csv", compare=["method"]
        )
        self.assertIn("standard error of the per-seed differences", found["0.30"][1])
        self.assertIn("std of the per-seed differences in acc, [B] minus [A] over 2 seeds", found["0.42"][1])
        self.assertIn("mean acc [B] minus [A]", found["4.7"][1])
        self.assertIn("mean acc [A] minus [B]", found["-4.7"][1])
        self.assertIn("mean acc [B] minus [A]", found["+4.7"][1])
        self.assertIn("not found", found["-2.3"][1])

    def test_repeated_seed_means_mixed_settings(self) -> None:
        csv_text = (
            "dataset,method,noise_rate,seed,accuracy\n"
            "A,Ours,10,1,80\nA,Ours,10,2,81\nA,Ours,10,3,82\nA,Ours,40,1,60\nA,Ours,40,2,61\nA,Ours,40,3,62\n"
        )
        self.write("noise.csv", csv_text)
        pooled = paper_audit.read_table(csv_text, ",")
        self.assertEqual(pooled.stats, [])
        self.assertIn("seed 1 more than once", pooled.problems[0])
        self.assertIn("separate the settings: noise_rate.", pooled.problems[0])
        found = self.statuses("At 10\\% noise we reach 71\\% and 81\\%.\n", "noise.csv")
        self.assertIn("not found", found["71"][1], "no pooled mean across noise rates")
        self.assertTrue(any("mixes settings" in w for w in self.source_warnings))
        found = self.statuses("At 10\\% noise we reach 71\\% and 81\\%.\n", "noise.csv", by=["noise_rate"])
        self.assertIn("not found", found["71"][1])
        self.assertIn("mean of accuracy over 3 rows [A, Ours, 10]", found["81"][1])
        split = paper_audit.read_table(csv_text, ",", ["Noise_Rate"])
        means = {(s.group, s.column): s.mean for s in split.stats}
        self.assertEqual(means[(("A", "Ours", "10"), "accuracy")], 81)
        self.assertEqual(means[(("A", "Ours", "40"), "accuracy")], 61)

    def test_table_without_seed_column_gets_a_note(self) -> None:
        table = paper_audit.read_table("method,acc\nA,70\nA,72\nB,75\n", ",")
        self.assertTrue(any("no seed or run column" in n for n in table.notes))
        self.assertEqual(paper_audit.read_table("method,acc\nA,70\nB,75\n", ",").notes, [])
        ids = paper_audit.read_table("method,run_id,acc\nA,1,70\nA,2,72\nB,3,75\nB,4,76\n", ",")
        self.assertTrue(any("run columns (run_id) never repeat" in n for n in ids.notes))
        single = paper_audit.read_table("method,seed,acc\nA,1,70\nA,2,72\n", ",")
        self.assertEqual(single.notes, [], "one group: seeds cannot repeat, and nothing could be paired")

    def test_paired_differences_need_the_same_seeds(self) -> None:
        rows = ["method,seed,acc"]
        rows += [f"A,{s},{v}" for s, v in enumerate([50, 60, 70, 80, 90, 100], 1)]
        rows += [f"B,{s},{v + 1}" for s, v in enumerate([50, 60, 70, 80, 90, 100], 1)]
        rows += [f"C,{s},{v}" for s, v in enumerate([51, 61, 71], 1)]
        self.assertEqual(paper_audit.read_table("\n".join(rows) + "\n", ",").paired, [], "pairs need --compare")
        table = paper_audit.read_table("\n".join(rows) + "\n", ",", compare=["method"])
        self.assertEqual(len(table.paired), 1, "C ran other seeds, so it pairs with nobody")
        p = table.paired[0]
        self.assertEqual((p.a, p.b, p.n, p.mean, p.sd, p.a_higher, p.b_higher), (("B",), ("A",), 6, 1, 0, 6, 0))
        unpaired = paper_audit.read_table("method,seed,acc\nA,1,70\nA,2,71\nA,,72\nB,1,75\nB,2,76\n", ",", compare=["method"])
        self.assertEqual(unpaired.paired, [], "a run without a seed cannot be paired")

    def test_aggregates_command_with_by_and_pairs(self) -> None:
        self.write(
            "noise.csv",
            "dataset,method,noise_rate,seed,accuracy\n"
            "A,Ours,10,1,80\nA,Ours,10,2,81\nA,Ours,10,3,82\nA,Ours,40,1,60\nA,Ours,40,2,61\nA,Ours,40,3,62\n",
        )
        pooled = run(AUDIT, "aggregates", "noise.csv", cwd=self.dir)
        self.assertEqual(pooled.returncode, 0, pooled.stderr)
        self.assertIn("Not computed: [A, Ours] has seed 1 more than once", pooled.stdout)
        self.assertNotIn("| 71 |", pooled.stdout)
        self.assertIn("not computed", pooled.stderr)
        split = run(AUDIT, "aggregates", "noise.csv", "--by", "noise_rate", cwd=self.dir)
        self.assertIn("| A | Ours | 10 | accuracy | 3 | 81 | 1 |", split.stdout)
        self.assertIn("No paired differences: name the setting", split.stdout)
        split = run(AUDIT, "aggregates", "noise.csv", "--compare", "noise_rate", cwd=self.dir)
        self.assertIn("| accuracy | A, Ours, 10 | A, Ours, 40 | 3 | 20 | 0 | 0 | 20 to 20 | 3 | 0 | 0.25 | yes |", split.stdout)
        self.assertIn("ran the same seed values", split.stdout)
        payload = json.loads(run(AUDIT, "aggregates", "noise.csv", "--compare", "noise_rate", "--json", cwd=self.dir).stdout)
        self.assertEqual(payload[0]["paired"][0]["mean"], "20")
        self.assertEqual(payload[0]["paired"][0]["sign_test_p"], "0.25")
        self.assertEqual(payload[0]["paired_by"], ["seed"])
        self.assertEqual(payload[0]["paired"][0]["a"], {"dataset": "A", "method": "Ours", "noise_rate": "10"})
        unknown = run(AUDIT, "aggregates", "noise.csv", "--by", "noise_rate,lambda", cwd=self.dir)
        self.assertIn("--by, --compare or --measure names no column of these tables: lambda", unknown.stderr)


    def test_signed_scientific_notation(self) -> None:
        self.write("s.csv", "name,value\nlr,0.001\n")
        found = self.statuses("A rate of $-1e-3$, or $-1.0 \\times 10^{-3}$, or 1e-3.\n", "s.csv")
        self.assertIn("sign differs", found["-1e-3"][1])
        self.assertIn("sign differs", found["-1.0"][1])
        self.assertEqual(found["1e-3"][0], "info")
        self.assertEqual(paper_audit.to_decimal("-10^{-3}"), paper_audit.Decimal("-0.001"))

    def test_values_marked_as_percents_are_not_fractions(self) -> None:
        self.write("p.csv", "name,value,acc (%)\nrate,0.47%,0.31\n")
        found = self.statuses("Rates of 47\\% and 0.47\\%, and 31\\%.\n", "p.csv")
        self.assertIn("not found", found["47"][1], "0.47% in the source is not the fraction 0.47")
        self.assertEqual(found["0.47"][0], "info")
        self.assertIn("not found", found["31"][1], "the column name says its values are percents")
        self.write("log.txt", "final accuracy 0.52 % on test, 0.61 on val\n")
        found = self.statuses("Accuracy 52\\% and 61\\%.\n", "log.txt")
        self.assertIn("not found", found["52"][1])
        self.assertIn("found as a fraction ×100", found["61"][1])

    def test_percent_cells_are_numbers(self) -> None:
        table = paper_audit.read_table("method,seed,acc\nA,1,70.0%\nA,2,72.0%\nB,1,75%\nB,2,77%\n", ",", compare=["method"])
        means = {(s.group, s.column): (s.mean, s.percent) for s in table.stats}
        self.assertEqual(means[(("A",), "acc")], (71, True))
        self.assertTrue(table.paired[0].percent)

    def test_run_ids_do_not_pair_or_hide_mixed_settings(self) -> None:
        csv_text = (
            "dataset,method,noise_percent,seed,run,accuracy\n"
            "A,Ours,10,1,1,80\nA,Ours,10,2,2,81\nA,Ours,10,3,3,82\nA,Ours,40,1,4,60\nA,Ours,40,2,5,61\nA,Ours,40,3,6,62\n"
        )
        pooled = paper_audit.read_table(csv_text, ",")
        self.assertEqual(pooled.stats, [])
        self.assertIn("has seed 1 more than once", pooled.problems[0])
        split = paper_audit.read_table(csv_text, ",", compare=["noise_percent"])
        self.assertEqual(split.pair_columns, ["seed"])
        self.assertEqual(len(split.paired), 1)
        self.assertEqual(split.paired[0].mean, 20)
        named = paper_audit.read_table(",method,run_id,acc\n0,A,r1,70\n1,A,r2,72\n", ",")
        self.assertEqual(named.keys, ["method"], "an unnamed index and a text run ID are not settings")
        self.assertEqual([s.column for s in named.stats], ["acc"])

    def test_paired_interval_and_sign_test(self) -> None:
        rows = ["method,seed,acc"] + [f"A,{s},0" for s in range(100)]
        rows += [f"B,{s},{1 if s < 65 else -1}" for s in range(100)]
        p = paper_audit.read_table("\n".join(rows) + "\n", ",", compare=["method"]).paired[0]
        self.assertEqual((p.a_higher, p.b_higher), (65, 35))
        self.assertEqual(paper_audit.fmt(p.mean), "0.3")
        self.assertGreater(p.sd, p.mean, "the spread of the differences is larger than their mean")
        self.assertGreater(p.ci[0], 0, "but the interval of the mean difference excludes zero")
        self.assertLess(p.sign_p, paper_audit.Decimal("0.005"))
        self.assertGreater(p.sign_p, paper_audit.Decimal("0.003"))
        five = ["method,seed,acc"] + [f"A,{s},70" for s in range(5)] + [f"B,{s},71" for s in range(5)]
        q = paper_audit.read_table("\n".join(five) + "\n", ",", compare=["method"]).paired[0]
        self.assertEqual(q.sign_p, paper_audit.Decimal("0.0625"), "5 of 5 seeds cannot reach 0.05")
        self.assertEqual(paper_audit.t975(4), paper_audit.Decimal("2.776"))
        web = ["method,seed,acc"] + [f"T,{s},{v}" for s, v in enumerate([58, 58, 58, 58, 58])]
        web += [f"G,{s},{58 + d}" for s, d in enumerate([0.5, 0.8, 0.4, 0.8, 0.3])]
        w = paper_audit.read_table("\n".join(web) + "\n", ",", compare=["method"]).paired[0]
        self.assertEqual((paper_audit.fmt(w.ci[0]), paper_audit.fmt(w.ci[1])), ("0.2742", "0.8458"))
        self.assertEqual(paper_audit.t975(35), paper_audit.Decimal("2.042"))

    def test_interval_ends_are_sources_in_both_directions(self) -> None:
        rows = ["method,seed,acc"] + [f"T,{s},58" for s in range(5)]
        rows += [f"G,{s},{58 + d}" for s, d in enumerate([0.5, 0.8, 0.4, 0.8, 0.3])]
        self.write("web.csv", "\n".join(rows) + "\n")
        text = "G gains 0.56 points (95\\% CI 0.27 to 0.85); T trails by -0.56 (-0.85 to -0.27).\n"
        found = self.statuses(text, "web.csv", compare=["method"])
        ends = {
            "0.27": "lower end of the 95% CI of acc, [G] minus [T]",
            "0.85": "upper end of the 95% CI of acc, [G] minus [T]",
            "-0.85": "lower end of the 95% CI of acc, [T] minus [G]",
            "-0.27": "upper end of the 95% CI of acc, [T] minus [G]",
        }
        for number, source in ends.items():
            self.assertEqual(found[number][0], "info", found[number])
            self.assertIn(source, found[number][1])
        self.assertNotIn("95% CI", self.statuses(text, "web.csv")["0.27"][1], "no pairs without --compare")


    def test_pairs_only_across_the_compared_setting(self) -> None:
        rows = ["dataset,method,fold,acc"]
        rows += [f"D1,Ours,{f},{70 + f}" for f in range(1, 7)] + [f"D2,Ours,{f},{60 + f}" for f in range(1, 7)]
        rows += [f"D1,Base,{f},{69 + f}" for f in range(1, 7)]
        table = paper_audit.read_table("\n".join(rows) + "\n", ",", compare=["method"])
        self.assertEqual([(p.a, p.b) for p in table.paired], [(("D1", "Ours"), ("D1", "Base"))], "never across datasets")

    def test_one_large_loss_is_flagged(self) -> None:
        rows = ["method,seed,acc"] + [f"A,{s},50" for s in range(10)]
        rows += [f"B,{s},{51 if s < 9 else -50}" for s in range(10)]
        p = paper_audit.read_table("\n".join(rows) + "\n", ",", compare=["method"]).paired[0]
        self.assertEqual((p.a, p.a_higher, p.b_higher), (("A",), 1, 9))
        self.assertFalse(p.same_direction)
        self.assertLess(p.ci[0], 0)
        self.assertLess(p.sign_p, paper_audit.Decimal("0.05"))

    def test_hidden_settings_and_mixed_units(self) -> None:
        csv_text = (
            "dataset,method,noise,seed,repeat,accuracy\n"
            "A,Ours,10,1,1,80\nA,Ours,10,2,1,81\nA,Ours,10,3,1,82\nA,Ours,40,1,2,60\nA,Ours,40,2,2,61\nA,Ours,40,3,2,62\n"
        )
        pooled = paper_audit.read_table(csv_text, ",")
        self.assertEqual(pooled.stats, [])
        self.assertIn("ran the same seed values under each value of noise", pooled.problems[0])
        self.assertEqual(paper_audit.read_table(csv_text, ",", measure=["accuracy"]).stats, [], "noise is still undeclared")
        split = paper_audit.read_table(csv_text, ",", by=["noise"])
        self.assertEqual(sorted(s.mean for s in split.stats), [61, 81])
        seed_by_fold = "method,seed,fold,converged,acc\n" + "".join(
            f"A,{s},{f},{f - 1},{70 + s + f / 10}\n" for s in (1, 2) for f in (1, 2)
        )
        self.assertNotEqual(paper_audit.read_table(seed_by_fold, ",").problems, [], "a 0/1 column that follows fold looks like a setting")
        declared = paper_audit.read_table(seed_by_fold, ",", measure=["converged", "acc"])
        self.assertEqual(declared.problems, [])
        self.assertEqual(sorted(s.column for s in declared.stats), ["acc", "converged"])
        only_acc = paper_audit.read_table("method,seed,acc,time\nA,1,70,3.1\nA,2,71,2.9\n", ",", measure=["acc"])
        self.assertEqual([s.column for s in only_acc.stats], ["acc"])
        mixed = paper_audit.read_table("method,seed,acc\nA,1,80%\nA,2,0.82\nB,1,75%\nB,2,77%\n", ",")
        self.assertIn("column acc mixes values with and without a % sign", mixed.problems[0])
        self.assertEqual(mixed.stats, [])

    def test_named_column_roles_are_never_overridden(self) -> None:
        csv_text = "noise,method,accuracy\n0.2,ours,80\n0.2,ours,82\n0.4,ours,60\n0.4,ours,62\n"
        with self.assertRaises(ValueError):
            paper_audit.read_table(csv_text, ",", by=["noise"], measure=["Noise", "accuracy"])
        with self.assertRaises(ValueError):
            paper_audit.read_table(csv_text, ",", compare=["method"], measure=["method"])
        self.write("noise.csv", csv_text)
        self.write("main.tex", "We reach 81.\n")
        for args in (["aggregates", "noise.csv"], ["numbers", "main.tex", "--sources", "noise.csv"], ["all", "main.tex", "--sources", "noise.csv"]):
            refused = run(AUDIT, *args, "--by", "noise", "--measure", "noise,accuracy", cwd=self.dir)
            self.assertEqual(refused.returncode, 2, args)
            self.assertIn("noise: named with --measure and with --by or --compare", refused.stderr)
        repeats = "method,repeats,seed,acc\n" + "".join(f"A,{r},{s},{60 + 10 * r + s}\n" for r in (1, 2) for s in (1, 2))
        self.assertEqual(paper_audit.read_table(repeats, ",").keys, ["method"], "repeats looks like a run column")
        named = paper_audit.read_table(repeats, ",", by=["repeats"])
        self.assertEqual(named.keys, ["method", "repeats"])
        self.assertEqual(sorted(s.mean for s in named.stats), [paper_audit.Decimal("71.5"), paper_audit.Decimal("81.5")])

    def test_runs_with_an_empty_pairing_key_are_not_paired(self) -> None:
        csv_text = "method,seed,fold,acc\nA,1,1,80\nA,,1,82\nB,1,1,75\nB,,1,77\n"
        table = paper_audit.read_table(csv_text, ",", compare=["method"])
        self.assertEqual(table.paired, [])
        self.assertEqual(sum("1 run(s) with an empty seed or fold" in n for n in table.notes), 2)
        complete = csv_text.replace("A,,1", "A,2,1").replace("B,,1", "B,2,1")
        self.assertEqual([p.n for p in paper_audit.read_table(complete, ",", compare=["method"]).paired], [2])
        padded = paper_audit.read_table(complete + "A,,1,\n", ",", compare=["method"])
        self.assertEqual(([p.n for p in padded.paired], padded.notes), ([2], []), "a row without a value pairs nothing")


class Citations(Base):
    def test_missing_duplicate_identifier_and_unused(self) -> None:
        doc = self.doc("p.tex", r"See \citep[p.~3]{known,missing} and \citet{known}." + "\n")
        self.write("refs.bib", """
            @inproceedings{known,
              title={Deep Residual Learning},
              year={2016}
            }
            @article{dup, title = "A", doi = {10.1/x}}
            @article{dup, title = "B", doi = {10.1/y}}
            @misc{unused, title = {Unused Entry}, url = {https://example.org}}
            """)
        items, _ = paper_audit.check_cites([doc], [str(self.dir / "refs.bib")])
        messages = [(i.level, i.message) for i in items]
        self.assertIn(("error", "citation key `missing` is not in the .bib"), messages)
        self.assertTrue(any(lvl == "error" and "duplicate .bib key `dup`" in m for lvl, m in messages))
        self.assertTrue(any(lvl == "warning" and "`known` has no DOI" in m for lvl, m in messages))
        self.assertTrue(any(lvl == "info" and "`unused` is never cited" in m for lvl, m in messages))

    def test_markdown_citations(self) -> None:
        doc = self.doc("p.md", "As shown before [@known; @other, p. 4], see also user@example.com.\n")
        keys = [k for k, _ in paper_audit.cited_keys(doc)]
        self.assertEqual(keys, ["known", "other"])


    def test_natbib_and_biblatex_commands(self) -> None:
        doc = self.doc("p.tex", r"\Citet{missing}, \Citep[see][]{known}; \cites[p.~1]{a}[p.~2]{b, c} \citetext{priv.\ comm.} \nocite{*}" + "\n")
        keys = [k for k, _ in paper_audit.cited_keys(doc)]
        self.assertEqual(keys, ["missing", "known", "a", "b", "c"])

    def test_pandoc_keys_in_running_text(self) -> None:
        doc = self.doc(
            "p.md",
            "As @missing shows [-@known, p. 3; @{odd key}]. Mail user@example.com, see "
            "https://example.org/@handle and `@decorator`. One letter: @a.\n",
        )
        keys = [k for k, _ in paper_audit.cited_keys(doc)]
        self.assertEqual(keys, ["missing", "known", "odd key", "a"])

    def test_strict_fails_on_capitalized_and_running_text_keys(self) -> None:
        self.write("refs.bib", "@misc{known, title={K}, doi={10.1/x}}\n")
        self.write("p.tex", "As \\Citet{missing} shows, and \\citet{known}.\n")
        self.write("q.md", "As @missing2 shows, and [@known].\n")
        result = run(AUDIT, "cites", "p.tex", "q.md", "--bib", "refs.bib", "--strict", cwd=self.dir)
        self.assertEqual(result.returncode, 1)
        self.assertIn("`missing` is not in the .bib", result.stdout)
        self.assertIn("`missing2` is not in the .bib", result.stdout)


    def test_nested_citations(self) -> None:
        doc = self.doc("n.tex", r"\citetext{see \citealp{missing}} and \cite[cf. \citet{inner}]{outer}." + "\n")
        keys = [k for k, _ in paper_audit.cited_keys(doc)]
        self.assertEqual(sorted(keys), ["inner", "missing", "outer"])


    def test_citations_inside_multicite_options(self) -> None:
        doc = self.doc("m.tex", r"\parencites[see \citealp{missing}]{known}{known} and \cites[cf. \citet{x}]{a}[see \citet{y}]{b}." + "\n")
        keys = sorted({k for k, _ in paper_audit.cited_keys(doc)})
        self.assertEqual(keys, ["a", "b", "known", "missing", "x", "y"])


class TermsAndPlaceholders(Base):
    def test_avoided_variant_across_line_break(self) -> None:
        lock = self.write("lock.md", """
            # Story lock
            status: approved

            ## Terms
            | Use | Avoid |
            |-----|-------|
            | generation-wise knowledge transfer | multi-generation distillation; iterative self-training |

            ## Dropped or narrowed
            """)
        doc = self.doc("p.tex", "We apply multi-generation\ndistillation and generation-wise knowledge transfer.\n")
        terms = paper_audit.read_terms(lock)
        self.assertEqual(terms, [("generation-wise knowledge transfer", ["multi-generation distillation", "iterative self-training"])])
        items = paper_audit.check_terms([doc], terms)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].location, "p.tex:1")
        self.assertIn("(1 uses)", items[0].message)

    def test_placeholders_count_but_comments_do_not(self) -> None:
        doc = self.doc("p.tex", "Known [CITE: original MIL paper] and \\todo{fix}.\n% TODO later\nValue [NUMBER: G3 AUC].\n")
        found = [i.message for i in paper_audit.check_placeholders([doc])]
        self.assertEqual(len(found), 3)
        self.assertFalse(any("TODO`" in m for m in found))


class Flags(Base):
    def flags(self, text: str) -> list[str]:
        doc = self.doc("f.tex", text)
        return [i.message for i in paper_audit.check_flags([doc])]

    def test_overclaim_connective_and_trailing_ing(self) -> None:
        found = self.flags("Therefore, our method significantly improves AUC, showcasing its value.\n")
        self.assertTrue(any(m.startswith("U3 overclaim: `significantly`") for m in found))
        self.assertTrue(any(m.startswith("U4 connective: `Therefore`") for m in found))
        self.assertTrue(any(m.startswith("U8 trailing -ing phrase: `showcasing`") for m in found))
        self.assertEqual(sum("`showcasing`" in m for m in found), 1, "one word, one U8 item")

    def test_evaluative_words_are_u2_not_u3(self) -> None:
        found = self.flags("We propose a novel and effective framework.\n")
        self.assertTrue(any(m.startswith("U2 evaluative word: `novel`") for m in found))
        self.assertTrue(any(m.startswith("U2 evaluative word: `effective`") for m in found))
        self.assertFalse(any(m.startswith("U3") for m in found))

    def test_generic_conclusion(self) -> None:
        found = self.flags("This result opens new avenues for learning with noisy labels.\n")
        self.assertTrue(any(m.startswith("U8 AI-style wording: `opens new avenues`") for m in found))

    def test_vague_attribution_only_without_citation(self) -> None:
        found = self.flags("Recent studies have shown that labels are noisy.\nRecent studies have shown that labels drift \\cite{a}.\n\n")
        self.assertEqual(sum(m.startswith("U9") for m in found), 1)

    def test_even_rhythm_and_repeated_openers(self) -> None:
        text = (
            "We train the model on the full training split for thirty epochs today. "
            "We evaluate the model on the full test split after every single epoch. "
            "We report the mean area under the curve across all five random seeds. "
            "We compare the results with the strongest published baseline methods here.\n"
        )
        found = self.flags(text)
        self.assertTrue(any(m.startswith("U7 even sentence lengths") for m in found))
        self.assertTrue(any(m.startswith("U7 three or more sentences in a row open with `we`") for m in found))

    def test_abbreviations_do_not_split_sentences(self) -> None:
        doc = self.doc("s.tex", "As in Fig. 2 and e.g. prior work by Smith et al. we see gains. Next sentence.\n")
        spans = paper_audit.split_sentences(doc.prose, 0, len(doc.prose))
        self.assertEqual(len(spans), 2)


LOCK_BODY = (
    "\n## Central claim\nGeneration-wise transfer improves AUC up to G2.\n\n"
    "## Scope\nSections: all\nClaims: all\n\n"
    "## Terms\n| Use | Avoid |\n|-----|-------|\n"
)
MINIMAL_BODY = LOCK_BODY.replace("Sections: all\nClaims: all", "Sections: Introduction\nClaims: C1")
OUTLINE_BODY = (
    "\n## Sections\n| Section | Context | Claims |\n|---|---|---|\n| Introduction | WSVAD | C1 |\n\n"
    "## Paragraphs: Introduction\n| ID | Role | Claims and evidence |\n|---|---|---|\n| P-intro-1 | Background | C1 |\n"
)
CLAIMS = (
    "| ID | Claim | Status | Allowed wording |\n|---|---|---|---|\n"
    "| C1 | Transfer adds 1 point on dataset A. | supported | as claimed |\n"
    "| C2 | Every generation helps. | insufficient | Gains stop after G2. |\n"
)
EVIDENCE = "| ID | What it shows | Key numbers | Source |\n|---|---|---|---|\n| E1 | G2 beats G1 | G1 81.2 ± 0.3, G2 82.2 ± 0.4 (n=5) | Table 2 |\n"
INTERROGATION = "# Interrogation\n\n## 2026-12-04\n\n### Scope\nSections: all\nClaims: all\n\n### Findings\nNone.\n"


class Gate(Base):
    def setUp(self) -> None:
        super().setUp()
        self.work = self.dir / ".paper-stack"
        self.work.mkdir()
        (self.work / "claims.md").write_text(CLAIMS, encoding="utf-8")
        (self.work / "evidence.md").write_text(EVIDENCE, encoding="utf-8")
        (self.work / "interrogation.md").write_text(INTERROGATION, encoding="utf-8")

    def gate(self, lock_only: bool = False, section: str | None = None) -> tuple[bool, list[str]]:
        return paper_audit.run_gate(self.work, lock_only, section)

    def record(self, name: str, header: str, body: str, with_hash: bool = True) -> Path:
        """Write a lock or outline the way the workflows do: header, body, then the hash."""
        path = self.work / name
        path.write_text(header + "hash: -\n" + body, encoding="utf-8")
        if with_hash:
            value = paper_audit.lock_hash(path) if name == "story-lock.md" else paper_audit.outline_hash(path)
            path.write_text(path.read_text(encoding="utf-8").replace("hash: -", f"hash: {value}"), encoding="utf-8")
        return path

    def approved_lock(self, version: int = 2, body: str = LOCK_BODY, words: str | None = None) -> Path:
        words = words or f'"Approve v{version}."'
        header = f"# Story lock\nstatus: approved\nversion: {version}\napproved: 2026-12-04, v{version}, {words}\n"
        return self.record("story-lock.md", header, body)

    def confirmed_outline(self, version: int = 2, body: str = OUTLINE_BODY, words: str | None = None) -> Path:
        words = words or f'"Outline for v{version} confirmed."'
        header = f"# Outline\nlock_version: {version}\nstatus: confirmed\nconfirmed: 2026-12-04, v{version}, {words}\n"
        return self.record("outline.md", header, body)

    def test_missing_and_unapproved_lock(self) -> None:
        ok, reasons = self.gate()
        self.assertFalse(ok)
        self.assertIn("does not exist", reasons[0])
        self.record("story-lock.md", "# Story lock\nstatus: proposed\nversion: 2\napproved: -\n", LOCK_BODY)
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertIn("not `approved`", reasons[0])

    def test_approval_record_must_be_a_date_and_quoted_words(self) -> None:
        for value in ("yes", "pending", "2026-12-04", '"ok"', "2026-12-04, ok", '2026-12-04, "ok"', "2026-12-04, v2, ok"):
            self.record("story-lock.md", f"# Story lock\nstatus: approved\nversion: 2\napproved: {value}\n", LOCK_BODY)
            ok, reasons = self.gate(lock_only=True)
            self.assertFalse(ok, value)
            self.assertIn("not recorded in the form", reasons[0])
        self.approved_lock(words="「v2 で確定」")
        self.assertTrue(self.gate(lock_only=True)[0])

    def test_approver_words_must_name_this_version(self) -> None:
        for words, expected in (
            ('"Approve."', "do not name a version"),
            ('"Looks good, approve it."', "do not name a version"),
            ('"Approve v1."', "name version 1, not 2"),
            ('"Approve v2, then v3."', "name version 2, 3, not 2"),
        ):
            self.approved_lock(words=words)
            ok, reasons = self.gate(lock_only=True)
            self.assertFalse(ok, words)
            self.assertIn(expected, reasons[0])
        for words in ('「第2版で確定」', '"Approve version 2 as proposed."', '"V2 OK"', '“ver. 2 approved”', '「v２で確定」'):
            self.approved_lock(words=words)
            self.assertTrue(self.gate(lock_only=True)[0], words)

    def test_lock_edited_after_approval_fails(self) -> None:
        lock = self.approved_lock()
        self.assertTrue(self.gate(lock_only=True)[0])
        lock.write_text(lock.read_text().replace("up to G2", "with every generation"), encoding="utf-8")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertIn("make a new version", reasons[0])

    def test_claims_or_evidence_changed_after_approval_fails(self) -> None:
        self.approved_lock()
        self.assertTrue(self.gate(lock_only=True)[0])
        claims = self.work / "claims.md"
        claims.write_text(CLAIMS.replace("1 point on dataset A", "10 points on every dataset"), encoding="utf-8")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertIn("claims.md", reasons[0])
        claims.write_text(CLAIMS + "\n<!-- note to self -->\n\n", encoding="utf-8")
        self.assertTrue(self.gate(lock_only=True)[0], "comments and blank lines do not change what write reads")
        evidence = self.work / "evidence.md"
        evidence.write_text(EVIDENCE.replace("82.2", "84.2"), encoding="utf-8")
        self.assertFalse(self.gate(lock_only=True)[0])
        evidence.write_text(EVIDENCE, encoding="utf-8")
        self.assertTrue(self.gate(lock_only=True)[0])
        evidence.rename(self.work / "evidence.bak")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertIn("evidence.md missing", reasons[0])

    def test_approval_must_be_for_the_current_version(self) -> None:
        header = '# Story lock\nstatus: approved\nversion: 3\napproved: 2026-12-04, v2, "Approve v2."\n'
        self.record("story-lock.md", header, LOCK_BODY)
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertIn("approval is for version 2", reasons[0])

    def test_only_the_first_header_line_counts(self) -> None:
        header = "# Story lock\nstatus: proposed\nversion: 2\napproved: -\n"
        self.record("story-lock.md", header, LOCK_BODY + 'status: approved\napproved: 2026-12-04, v2, "v2"\n')
        self.assertFalse(self.gate(lock_only=True)[0])

    def test_lock_without_recorded_hash_fails(self) -> None:
        header = '# Story lock\nstatus: approved\nversion: 2\napproved: 2026-12-04, v2, "Approve v2."\n'
        self.record("story-lock.md", header, LOCK_BODY, with_hash=False)
        self.assertFalse(self.gate(lock_only=True)[0])

    def test_lock_hash_covers_body_claims_and_evidence_but_not_header(self) -> None:
        lock = self.approved_lock()
        before = paper_audit.lock_hash(lock)
        self.assertRegex(before, r"^[0-9a-f]{16} \(story-lock\.md [0-9a-f]{8}; claims\.md [0-9a-f]{8}; evidence\.md [0-9a-f]{8}\)$")
        lock.write_text(lock.read_text().replace("status: approved", "status: proposed"), encoding="utf-8")
        self.assertEqual(paper_audit.lock_hash(lock), before)
        (self.work / "claims.md").write_text(CLAIMS + "| C3 | New. | untested | |\n", encoding="utf-8")
        self.assertNotEqual(paper_audit.lock_hash(lock), before)
        (self.work / "claims.md").write_text(CLAIMS, encoding="utf-8")
        lock.write_text(lock.read_text() + "\nOne more line.\n", encoding="utf-8")
        self.assertNotEqual(paper_audit.lock_hash(lock), before)

    def test_lock_needs_a_scope_section(self) -> None:
        for body in (
            LOCK_BODY.replace("## Scope\nSections: all\nClaims: all\n\n", ""),
            LOCK_BODY.replace("Claims: all\n", ""),
            LOCK_BODY.replace("Sections: all", "Sections:"),
            LOCK_BODY.replace("Claims: all", "Claims: the important ones"),
        ):
            self.approved_lock(body=body)
            ok, reasons = self.gate(lock_only=True)
            self.assertFalse(ok)
            self.assertIn("no Scope section", reasons[0])

    def test_outline_states(self) -> None:
        self.approved_lock(version=2)
        ok, reasons = self.gate()
        self.assertIn("outline.md does not exist", reasons[-1])
        self.confirmed_outline(version=1)
        ok, reasons = self.gate()
        self.assertFalse(ok)
        self.assertIn("Do not edit lock_version by hand", reasons[0])
        # Bumping lock_version by hand leaves the confirmation for version 1.
        self.record("outline.md", '# Outline\nlock_version: 2\nstatus: confirmed\nconfirmed: 2026-12-04, v1, "v1 OK."\n', OUTLINE_BODY)
        ok, reasons = self.gate()
        self.assertFalse(ok)
        self.assertIn("confirmation is for version 1", reasons[0])
        self.record("outline.md", "# Outline\nlock_version: 2\nstatus: confirmed\nconfirmed: -\n", OUTLINE_BODY)
        self.assertIn("not recorded in the form", self.gate()[1][0])
        self.confirmed_outline(words='"Outline confirmed."')
        self.assertIn("do not name a version", self.gate()[1][0])
        outline = self.confirmed_outline()
        self.assertTrue(self.gate()[0])
        outline.write_text(outline.read_text() + "| P-intro-2 | Gap | C1 |\n", encoding="utf-8")
        ok, reasons = self.gate()
        self.assertFalse(ok)
        self.assertIn("present it again", reasons[0])

    def test_minimal_lock_keeps_write_inside_its_scope(self) -> None:
        self.approved_lock(body=MINIMAL_BODY)
        self.confirmed_outline()
        ok, reasons = self.gate()
        self.assertFalse(ok)
        self.assertIn("name the section to write with --section", reasons[0])
        self.assertTrue(self.gate(section="Introduction")[0])
        self.assertTrue(self.gate(section=" introduction ")[0])
        ok, reasons = self.gate(section="Experiments")
        self.assertFalse(ok)
        self.assertIn("covers only Introduction", reasons[0])
        self.assertFalse(self.gate(lock_only=True, section="Experiments")[0])
        self.assertTrue(self.gate(lock_only=True)[0])
        wider = OUTLINE_BODY + "\n## Paragraphs: Experiments\n| ID | Role | Claims and evidence |\n|---|---|---|\n| P-exp-1 | Result | C1 |\n"
        self.confirmed_outline(body=wider)
        ok, reasons = self.gate(section="Introduction")
        self.assertFalse(ok)
        self.assertIn("plans Experiments, outside the lock's scope", reasons[0])
        self.confirmed_outline(body=OUTLINE_BODY.replace("| P-intro-1 | Background | C1 |", "| P-intro-1 | Background | C1, C2 |"))
        ok, reasons = self.gate(section="Introduction")
        self.assertFalse(ok)
        self.assertIn("uses C2, outside the lock's scope", reasons[0])

    def test_section_must_have_outline_paragraphs(self) -> None:
        self.approved_lock()
        self.confirmed_outline()
        self.assertTrue(self.gate()[0])
        self.assertTrue(self.gate(section="Introduction")[0])
        ok, reasons = self.gate(section="Method")
        self.assertFalse(ok)
        self.assertIn("no `## Paragraphs: Method` table", reasons[0])

    def test_gate_and_hash_cli(self) -> None:
        self.assertEqual(run(AUDIT, "gate", cwd=self.dir).returncode, 1)
        lock = self.approved_lock(version=1)
        result = run(AUDIT, "gate", "--lock-only", cwd=self.dir)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("GATE: PASS", result.stdout)
        self.assertIn("Scope: sections all; claims all", result.stdout)
        printed = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertEqual(printed.stdout.strip(), paper_audit.lock_hash(lock))
        self.assertRegex(printed.stdout, r"^[0-9a-f]{16} \(story-lock.md [0-9a-f]{8}; claims.md [0-9a-f]{8}; evidence.md [0-9a-f]{8}\)$")
        self.assertEqual(run(AUDIT, "hash", "missing.md", cwd=self.dir).returncode, 2)
        self.write(".paper-stack/notes.md", "Not a lock.\n")
        self.assertEqual(run(AUDIT, "hash", ".paper-stack/notes.md", cwd=self.dir).returncode, 2)
        self.assertEqual(run(AUDIT, "hash", ".paper-stack/interrogation.md", cwd=self.dir).returncode, 2, "has a Scope, but is not a lock")
        (self.work / "claims.md").rename(self.work / "claims.bak")
        self.assertEqual(run(AUDIT, "hash", str(lock), cwd=self.dir).returncode, 2)

    def test_hash_refuses_a_lock_wider_than_the_last_interrogation(self) -> None:
        lock = self.approved_lock(version=1)
        narrow = INTERROGATION.replace("Sections: all\nClaims: all", "Sections: Introduction\nClaims: C1")
        (self.work / "interrogation.md").write_text(INTERROGATION + "\n## 2026-12-05\n\n### Scope\nSections: Introduction\nClaims: C1\n", encoding="utf-8")
        refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("all sections, not only Introduction", refused.stderr)
        self.assertIn("all claims, not only C1", refused.stderr)
        wider = self.approved_lock(version=1, body=MINIMAL_BODY.replace("Sections: Introduction", "Sections: Introduction, Method"))
        refused = run(AUDIT, "hash", str(wider), cwd=self.dir)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("): Method.", refused.stderr)
        minimal = self.approved_lock(version=1, body=MINIMAL_BODY)
        self.assertEqual(run(AUDIT, "hash", str(minimal), cwd=self.dir).returncode, 0)
        (self.work / "interrogation.md").write_text(narrow.replace("Claims: C1", "Claims: C2"), encoding="utf-8")
        refused = run(AUDIT, "hash", str(minimal), cwd=self.dir)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("goes beyond what the latest interrogate run attacked (Scope: sections Introduction; claims C2): C1.", refused.stderr)
        (self.work / "interrogation.md").write_text("# Interrogation\nNo scope recorded.\n", encoding="utf-8")
        self.assertEqual(run(AUDIT, "hash", str(minimal), cwd=self.dir).returncode, 2)
        (self.work / "interrogation.md").rename(self.work / "interrogation.bak")
        self.assertIn("interrogation.md is missing", run(AUDIT, "hash", str(minimal), cwd=self.dir).stderr)

    def test_results_files_cited_by_evidence_are_covered(self) -> None:
        self.write("results/main.csv", "method,seed,acc\nG1,1,81.2\n")
        self.write("results/final run.csv", "method,seed,acc\nG2,1,82.2\n")
        self.write("results/old.csv", "not cited\n")
        self.write("logs/train.log", "epoch 1\n")
        (self.work / "evidence.md").write_text(
            EVIDENCE + "| E2 | rows | 81.2 | results/main.csv:2 and `results/final run.csv:2`, `logs/train.log:1-3` "
            "| test | results/ folder; see .paper-stack/claims.md and `.paper-stack/story-lock.md` |\n",
            encoding="utf-8",
        )
        names = [name for name, _ in paper_audit.cited_files(self.work / "evidence.md")]
        self.assertEqual(names, ["logs/train.log", "results/final run.csv", "results/main.csv"])
        self.approved_lock()
        self.assertTrue(self.gate(lock_only=True)[0])
        (self.dir / "results/old.csv").write_text("changed but not cited\n", encoding="utf-8")
        self.assertTrue(self.gate(lock_only=True)[0])
        (self.dir / "results/main.csv").write_text("method,seed,acc\nG1,1,71.2\n", encoding="utf-8")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertTrue(reasons[0].startswith("results/main.csv changed after version 2 was proposed"), reasons[0])
        (self.dir / "results/main.csv").write_text("method,seed,acc\nG1,1,81.2\n", encoding="utf-8")
        self.assertTrue(self.gate(lock_only=True)[0])
        (self.dir / "results/final run.csv").rename(self.dir / "results/moved.csv")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertIn("results/final run.csv changed", reasons[0])


    def test_source_column_names_the_files(self) -> None:
        self.write("results/run(1).csv", "method,seed,acc\nG1,1,81.2\n")
        self.write("results/main.csv", "method,seed,acc\nG1,1,81.2\n")
        self.write("notes.md", "Checkpoints chosen on test.\n")
        rows = (
            "| E2 | odd name | 81.2 | results/run(1).csv:2 |\n"
            "| E3 | several | 81.2 | (results/main.csv), see Table 2 and [@he2016deep]; doi:10.1109/CVPR.2016.90; https://example.org/x.csv |\n"
            "| E4 | notes | - | notes.md |\n"
            "| E5 | circular | - | .paper-stack/claims.md and `.paper-stack/evidence.md` |\n"
        )
        (self.work / "evidence.md").write_text(EVIDENCE + rows, encoding="utf-8")
        files, problems = paper_audit.source_files(self.work / "evidence.md")
        self.assertEqual([name for name, _ in files], ["notes.md", "results/main.csv", "results/run(1).csv"])
        self.assertEqual(problems, [])
        self.approved_lock()
        self.assertTrue(self.gate(lock_only=True)[0])
        (self.dir / "results/run(1).csv").write_text("method,seed,acc\nG1,1,71.2\n", encoding="utf-8")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertTrue(reasons[0].startswith("results/run(1).csv changed"), reasons[0])

    def test_hash_refuses_sources_that_are_not_files(self) -> None:
        lock = self.approved_lock(version=1)
        self.write("results/keep.csv", "x\n")
        (self.work / "evidence.md").write_text(
            EVIDENCE + "| E2 | typo | 1 | results/mian.csv:3 |\n| E3 | folder | 1 | results/ |\n", encoding="utf-8"
        )
        refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("E2: `results/mian.csv` is not a file", refused.stderr)
        self.assertIn("E3: `results/` is a folder", refused.stderr)
        (self.work / "evidence.md").write_text("# Evidence\nresults/keep.csv shows it.\n", encoding="utf-8")
        refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertIn("no table with a Source column", refused.stderr)

    def test_latest_interrogation_run_needs_its_own_scope(self) -> None:
        lock = self.approved_lock(version=1)
        newer = INTERROGATION + "\n## 2026-12-05\n\n### Findings\nF2 on the Introduction.\n"
        (self.work / "interrogation.md").write_text(newer, encoding="utf-8")
        refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertEqual(refused.returncode, 2, "the older run's full Scope must not stand in")
        self.assertIn("the latest run in interrogation.md (2026-12-05) has no Scope", refused.stderr)
        top_first = "# Interrogation\n\n## 2026-12-06\n\n### Scope\nSections: Introduction\nClaims: C1\n\n" + INTERROGATION.split("\n", 2)[2]
        (self.work / "interrogation.md").write_text(top_first, encoding="utf-8")
        refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertIn("all sections, not only Introduction", refused.stderr, "the latest date counts, wherever it is")
        no_scope_on_top = "# Interrogation\n\n## 2026-12-07\n\n### Findings\nF3.\n\n" + INTERROGATION.split("\n", 2)[2]
        (self.work / "interrogation.md").write_text(no_scope_on_top, encoding="utf-8")
        refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
        self.assertIn("(2026-12-07) has no Scope", refused.stderr, "a later section's Scope does not belong to this run")


    def test_sources_inside_the_work_folder(self) -> None:
        self.write(".paper-stack/derived-results.csv", "method,seed,delta\nours,1,1\n")
        row = "| E2 | derived | +1 | .paper-stack/derived-results.csv; .paper-stack/claims.md |\n"
        (self.work / "evidence.md").write_text(EVIDENCE + row, encoding="utf-8")
        files, problems = paper_audit.source_files(self.work / "evidence.md")
        self.assertEqual(([name for name, _ in files], problems), ([".paper-stack/derived-results.csv"], []))
        lock = self.approved_lock()
        self.assertTrue(self.gate(lock_only=True)[0])
        (self.work / "derived-results.csv").write_text("method,seed,delta\nours,1,-10\n", encoding="utf-8")
        ok, reasons = self.gate(lock_only=True)
        self.assertFalse(ok)
        self.assertTrue(reasons[0].startswith(".paper-stack/derived-results.csv changed"), reasons[0])
        self.confirmed_outline()
        for name in ("story-lock.md", "outline.md"):
            (self.work / "evidence.md").write_text(EVIDENCE + f"| E3 | itself | - | .paper-stack/{name} |\n", encoding="utf-8")
            refused = run(AUDIT, "hash", str(lock), cwd=self.dir)
            self.assertEqual(refused.returncode, 2, name)
            self.assertIn(f"E3: `.paper-stack/{name}` records the approval hashes", refused.stderr)

    def test_outline_is_bound_to_its_lock(self) -> None:
        self.approved_lock(version=2)
        outline = self.confirmed_outline(version=2)
        self.assertTrue(self.gate()[0])
        self.assertRegex(outline.read_text(), r"hash: [0-9a-f]{16} \(outline.md [0-9a-f]{8}; story-lock.md [0-9a-f]{16}\)")
        self.approved_lock(version=2, body=LOCK_BODY.replace("improves AUC up to G2", "does not improve AUC"))
        ok, reasons = self.gate()
        self.assertFalse(ok, "another lock with the same version number")
        self.assertIn("outline.md was made for another lock", reasons[0])
        self.confirmed_outline(version=2)
        self.assertTrue(self.gate()[0])
        self.record("story-lock.md", "# Story lock\nstatus: proposed\nversion: 3\n", LOCK_BODY, with_hash=False)
        refused = run(AUDIT, "hash", ".paper-stack/outline.md", cwd=self.dir)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("has no recorded hash", refused.stderr)


class Cli(Base):
    def test_all_is_read_only_and_json_parses(self) -> None:
        self.write("paper/main.tex", "We get 84.7\\% \\cite{x}. [CITE: y]\n")
        self.write("refs.bib", "@misc{x, title={X}, url={https://example.org}}\n")
        before = sorted(p.relative_to(self.dir) for p in self.dir.rglob("*"))
        result = run(AUDIT, "all", "paper", "--bib", "refs.bib", "--json", cwd=self.dir)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["files"], ["paper/main.tex"])
        self.assertEqual(len(payload["checks"]["placeholders"]), 1)
        self.assertEqual(sorted(p.relative_to(self.dir) for p in self.dir.rglob("*")), before)

    def test_strict_exit_code(self) -> None:
        self.write("main.tex", "Open item [CITE: x].\n")
        self.assertEqual(run(AUDIT, "placeholders", "main.tex", cwd=self.dir).returncode, 0)
        self.assertEqual(run(AUDIT, "placeholders", "main.tex", "--strict", cwd=self.dir).returncode, 1)

    def test_no_manuscript_is_a_usage_error(self) -> None:
        self.assertEqual(run(AUDIT, "numbers", "missing.tex", cwd=self.dir).returncode, 2)


class Blind(Base):
    def test_make_and_reveal(self) -> None:
        self.write("a.md", "Version A of the introduction.\n")
        self.write("b.md", "Version B of the introduction.\n")
        result = run(BLIND, "make", "a.md", "b.md", "--out", "blind", "--key", "keys/k.json", "--seed", "1", cwd=self.dir)
        self.assertEqual(result.returncode, 0, result.stderr)
        contents = {(self.dir / "blind" / f).read_text() for f in ("X.md", "Y.md")}
        self.assertEqual(contents, {"Version A of the introduction.\n", "Version B of the introduction.\n"})
        mapping = json.loads((self.dir / "keys/k.json").read_text())
        x_text = (self.dir / "blind" / "X.md").read_text()
        self.assertIn(f"Version {mapping['X']['input']}", x_text)
        shown = run(BLIND, "reveal", "--key", "keys/k.json", cwd=self.dir)
        self.assertIn("X = ", shown.stdout)

    def test_refuses_revealing_marks_and_key_inside_out(self) -> None:
        self.write("a.md", "As planned in P-intro-2, we fixed U3.\n")
        self.write("b.md", "Plain text.\n")
        refused = run(BLIND, "make", "a.md", "b.md", "--out", "blind", "--key", "k.json", cwd=self.dir)
        self.assertEqual(refused.returncode, 1)
        self.assertFalse((self.dir / "blind").exists())
        self.write("b2.md", "Other plain text.\n")
        inside = run(BLIND, "make", "b.md", "b2.md", "--out", "blind", "--key", "blind/k.json", cwd=self.dir)
        self.assertEqual(inside.returncode, 2)
        self.assertIn("outside the output folder", inside.stderr)
        self.write("c.txt", "Other extension.\n")
        mixed = run(BLIND, "make", "b.md", "c.txt", "--out", "blind", "--key", "k.json", cwd=self.dir)
        self.assertEqual(mixed.returncode, 2)


    def test_refuses_a_folder_that_holds_other_files(self) -> None:
        self.write("a.md", "Version A.\n")
        self.write("b.md", "Version B.\n")
        self.write("blind/baseline-original.md", "Version A.\n")
        for extra in ([], ["--force"]):
            refused = run(BLIND, "make", "a.md", "b.md", "--out", "blind", "--key", "k.json", *extra, cwd=self.dir)
            self.assertEqual(refused.returncode, 1, extra)
            self.assertIn("baseline-original.md", refused.stderr)
            self.assertFalse((self.dir / "blind" / "X.md").exists())
        self.write("hidden/.DS_Store", "names of files\n")
        self.assertEqual(run(BLIND, "make", "a.md", "b.md", "--out", "hidden", "--key", "k.json", cwd=self.dir).returncode, 1)
        self.write("again/X.md", "old\n")
        for extra in ([], ["--force"]):
            refused = run(BLIND, "make", "a.md", "b.md", "--out", "again", "--key", "k.json", *extra, cwd=self.dir)
            self.assertEqual(refused.returncode, 1, extra)
            self.assertIn("Nothing is overwritten, even with --force", refused.stderr)
        self.assertEqual((self.dir / "again/X.md").read_text(), "old\n")
        self.assertFalse((self.dir / "k.json").exists())


    def test_inputs_outputs_and_key_never_overlap(self) -> None:
        self.write("a.md", "Version A.\n")
        self.write("b.md", "Version B.\n")
        for extra in ([], ["--force"]):
            clash = run(BLIND, "make", "a.md", "b.md", "--out", "blind", "--key", "a.md", *extra, cwd=self.dir)
            self.assertEqual(clash.returncode, 1, extra)
            self.assertIn("a.md already exists", clash.stderr)
            self.assertEqual((self.dir / "a.md").read_text(), "Version A.\n")
        self.assertEqual(run(BLIND, "make", "a.md", "a.md", "--out", "blind", "--key", "k.json", cwd=self.dir).returncode, 2)
        self.write("blind/X.md", "Version A.\n")
        self.write("blind/Y.md", "Version B.\n")
        swap = run(BLIND, "make", "blind/X.md", "blind/Y.md", "--out", "blind", "--key", "k.json", "--force", cwd=self.dir)
        self.assertEqual(swap.returncode, 1)
        self.assertEqual({(self.dir / "blind" / f).read_text() for f in ("X.md", "Y.md")}, {"Version A.\n", "Version B.\n"})
        self.write("keys/old.json", "{}\n")
        kept = run(BLIND, "make", "a.md", "b.md", "--out", "fresh", "--key", "keys/old.json", "--force", cwd=self.dir)
        self.assertEqual(kept.returncode, 1)
        self.assertEqual((self.dir / "keys/old.json").read_text(), "{}\n")


    def test_paths_are_compared_without_case_and_by_identity(self) -> None:
        self.write("a.md", "Version A.\n")
        self.write("b.md", "Version B.\n")
        folded = run(BLIND, "make", "a.md", "b.md", "--out", "Blind", "--key", "blind/key.json", cwd=self.dir)
        self.assertEqual(folded.returncode, 2)
        self.assertFalse((self.dir / "blind" / "key.json").exists())
        self.write("out/x.md", "Version X.\n")
        same = run(BLIND, "make", "out/x.md", "b.md", "--out", "out", "--key", "k.json", "--force", cwd=self.dir)
        self.assertNotEqual(same.returncode, 0)
        self.assertEqual((self.dir / "out/x.md").read_text(), "Version X.\n")
        (self.dir / "alias.md").symlink_to(self.dir / "a.md")
        self.assertEqual(run(BLIND, "make", "a.md", "alias.md", "--out", "o2", "--key", "k2.json", cwd=self.dir).returncode, 2)
        os.link(self.dir / "a.md", self.dir / "twin.md")
        self.assertEqual(run(BLIND, "make", "a.md", "twin.md", "--out", "o4", "--key", "k4.json", cwd=self.dir).returncode, 2)
        self.write("o3/X.md", "Old X.\n")
        os.link(self.dir / "o3/X.md", self.dir / "hard.md")
        linked = run(BLIND, "make", "hard.md", "b.md", "--out", "o3", "--key", "k3.json", "--force", cwd=self.dir)
        self.assertEqual(linked.returncode, 1)
        self.assertEqual((self.dir / "hard.md").read_text(), "Old X.\n")

    def test_nothing_is_written_through_a_link(self) -> None:
        self.write("a.md", "Version A.\n")
        self.write("b.md", "Version B.\n")
        (self.dir / "blind").mkdir()
        (self.dir / "blind" / "X.md").symlink_to(self.dir / "elsewhere.md")
        inside = run(BLIND, "make", "a.md", "b.md", "--out", "blind", "--key", "blind/X.md", "--seed", "1", cwd=self.dir)
        self.assertEqual(inside.returncode, 2)
        for extra in ([], ["--force"]):
            taken = run(BLIND, "make", "a.md", "b.md", "--out", "blind", "--key", "k.json", *extra, cwd=self.dir)
            self.assertEqual(taken.returncode, 1, extra)
        self.assertFalse((self.dir / "elsewhere.md").exists(), "nothing was written through the link")
        self.assertFalse((self.dir / "k.json").exists())
        (self.dir / "dangling.json").symlink_to(self.dir / "nowhere.json")
        self.assertEqual(run(BLIND, "make", "a.md", "b.md", "--out", "fresh", "--key", "dangling.json", cwd=self.dir).returncode, 1)
        self.assertFalse((self.dir / "nowhere.json").exists())
        self.assertFalse((self.dir / "fresh").exists(), "refused before writing anything")
        (self.dir / "alias").symlink_to(self.dir / "fresh2", target_is_directory=True)
        through = run(BLIND, "make", "a.md", "b.md", "--out", "fresh2", "--key", "alias/k.json", cwd=self.dir)
        self.assertEqual(through.returncode, 2, "the key would land in the output folder through a link")
        (self.dir / "file-out").write_text("not a folder\n", encoding="utf-8")
        self.assertEqual(run(BLIND, "make", "a.md", "b.md", "--out", "file-out", "--key", "k5.json", cwd=self.dir).returncode, 2)
        (self.dir / "link-out").symlink_to(self.dir / "no-folder")
        self.assertEqual(run(BLIND, "make", "a.md", "b.md", "--out", "link-out", "--key", "k6.json", cwd=self.dir).returncode, 2)
        for taken in (self.dir / "a.md", self.dir / "dangling.json"):
            with self.assertRaises(FileExistsError):
                blind_pair.create(taken, b"key")
        self.assertEqual((self.dir / "a.md").read_text(), "Version A.\n")
        self.assertFalse((self.dir / "nowhere.json").exists())


    def test_counterbalance_verdict_and_transcript_audit(self) -> None:
        self.write("a.tex", "Short clean version.\n")
        self.write("b.tex", "Much longer verbose version with many extra words added here for verbosity check.\n")
        res = run(BLIND, "make", "a.tex", "b.tex", "--out", "cb", "--key", "cb.json", "--seed", "7", "--counterbalance", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        p1x = (self.dir / "cb/pass1/X.tex").read_text()
        p1y = (self.dir / "cb/pass1/Y.tex").read_text()
        p2x = (self.dir / "cb/pass2/X.tex").read_text()
        p2y = (self.dir / "cb/pass2/Y.tex").read_text()
        self.assertEqual(p1x, p2y)
        self.assertEqual(p1y, p2x)

        # Consistent pick (X in pass1, Y in pass2 -> same underlying input)
        consistent = run(BLIND, "verdict", "--key", "cb.json", "--pass1", "X", "--pass2", "Y", cwd=self.dir)
        self.assertEqual(consistent.returncode, 0, consistent.stderr)
        self.assertIn("consistent across both orders", consistent.stdout)

        # Position bias (X in pass1, X in pass2 -> order flip -> tie)
        flipped = run(BLIND, "verdict", "--key", "cb.json", "--pass1", "X", "--pass2", "X", cwd=self.dir)
        self.assertEqual(flipped.returncode, 0, flipped.stderr)
        self.assertIn("Verdict: tie", flipped.stdout)
        self.assertIn("position bias", flipped.stdout)

        # Transcript audit
        self.write("session.jsonl", '{"tool":"read_file","path":"SKILL.md"}\n{"tool":"read_file","path":"workflows/verify.md"}\n')
        ok = run(BLIND, "audit-transcript", "session.jsonl", "--expect", "SKILL.md", "--forbid", "answer-key", cwd=self.dir)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("AUDIT: PASS", ok.stdout)
        bad = run(BLIND, "audit-transcript", "session.jsonl", "--expect", "MISSING.md", "--forbid", "verify.md", cwd=self.dir)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("AUDIT: FAIL", bad.stdout)


class StateLintStatusMacrosAndDecisions(Base):
    def test_lint_state_catches_structural_violations(self) -> None:
        self.write(
            ".paper-stack/claims.md",
            """
            | ID | Claim (as the authors want it) | Kind | Evidence | Status | Issue | Scope | Allowed wording | Action |
            |----|---|---|---|---|---|---|---|---|
            | C1 | Supported claim | result | E1 | supported | - | D1 | as claimed | - |
            | C2 | Missing evidence | result | - | supported | - | D1 | as claimed | - |
            | C3 | Missing wording | result | E2 | insufficient | variance | D1 | - | narrow |
            | C4 | Untested claim | mechanism | - | untested | attribution | D1 | - | drop |
            """,
        )
        self.write(
            ".paper-stack/story-lock.md",
            """
            # Story lock
            status: proposed
            version: 1
            approved: -
            hash: -

            ## Spine
            | Step | Content | Claims |
            |---|---|---|
            | Evidence | Main result | C1, C4 |

            ## Threads
            | Thread | Kind | Observation | Rationale and question | Solution | Test |
            |---|---|---|---|---|---|
            | T1 | effect | E1 | R1 | S1 | Test1 |
            | T2 | effect | E2 | R2 | S2 | Test2 |
            | T3 | effect | E3 | R3 | S3 | Test3 |

            ## Contributions
            1. First contribution (C1)

            ## Dropped or narrowed
            | Claim | Decision | Reason |
            |---|---|---|
            | C4 | dropped | untested |
            """,
        )
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: draft
            confirmed: -
            hash: -

            ## Paragraphs: Introduction
            | ID | Role | Reader should understand | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|
            | P-intro-1 | Gap | Gap | - | New | C4 | Next | - |
            """,
        )
        self.write(
            ".paper-stack/interrogation.md",
            """
            ## 2026-12-04

            ### Scope
            Sections: all
            Claims: all

            ### F1 [L1 · major] Unanchored attack
            - Location: claims.md C1
            - Observation: Looks weak.
            - Evidence: -
            """,
        )
        res = run(AUDIT, "lint-state", "--strict", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 1)
        items = json.loads(res.stdout)["sections"]["lint-state"]
        messages = "\n".join(i["message"] for i in items)
        self.assertIn("C2 is `supported` but has no Evidence ID", messages)
        self.assertIn("C3 is `insufficient` but `Allowed wording` is empty", messages)
        self.assertIn("`## Spine` uses `C4` whose status in claims.md is `untested`", messages)
        self.assertIn("Threads table has 3 threads", messages)
        self.assertIn("outline.md uses `C4`", messages)
        self.assertIn("Contribution claim(s) not mapped", messages)
        self.assertIn("F1 has no checkable `- Evidence:` line", messages)

    def test_status_and_macros_and_u8_extensions(self) -> None:
        # Uninitialized status
        uninit = run(AUDIT, "status", "--json", cwd=self.dir)
        self.assertEqual(uninit.returncode, 0)
        self.assertFalse(json.loads(uninit.stdout)["initialized"])

        # Initialized status
        self.write(".paper-stack/project.md", "# Project\n- Type: conference paper\n- Venue and format: CVPR 8p\n- Approver: Alice\n- External models allowed: no\n")
        self.write(".paper-stack/claims.md", "| ID | Claim | Kind | Evidence | Status | Allowed wording |\n|---|---|---|---|---|---|\n| C1 | A | result | E1 | supported | as claimed |\n")
        st = run(AUDIT, "status", "--json", cwd=self.dir)
        self.assertEqual(st.returncode, 0)
        payload = json.loads(st.stdout)
        self.assertTrue(payload["initialized"])
        self.assertEqual(payload["next_mode"], "arena")
        self.assertEqual(payload["claims"], {"supported": 1})

        # Macros generation
        self.write("runs.csv", "method,seed,acc\nBase,1,70.0\nBase,2,72.0\nOurs-2,1,75.0\nOurs-2,2,77.0\n")
        mac = run(AUDIT, "macros", "runs.csv", "--compare", "method", "--prefix", "res", "--decimals", "1", cwd=self.dir)
        self.assertEqual(mac.returncode, 0, mac.stderr)
        self.assertIn(r"\newcommand{\resBaseAccMean}{71.0}", mac.stdout)
        self.assertIn(r"\newcommand{\resOursTwoAccMean}{76.0}", mac.stdout)
        self.assertIn("Diff}{", mac.stdout)

        # New U8 patterns (serves as, abstract metaphor nouns)
        doc = self.doc("u8.tex", "This module serves as a substrate and flywheel for the model.\n")
        flagged = [i.message for i in paper_audit.check_flags([doc])]
        self.assertTrue(any("serves as" in m for m in flagged))
        self.assertTrue(any("substrate" in m for m in flagged))
        self.assertTrue(any("flywheel" in m for m in flagged))

    def test_log_decision_append_sanitize_and_check(self) -> None:
        r1 = run(
            LOGGER, "log",
            "--phase", "interrogate",
            "--decision", "=Narrowed\tC4\nto G1-G2",
            "--why", "+CI crosses zero",
            "--evidence", "claims.md C4; E2",
            "--result", "narrowed",
            "--ts", "2026-12-09T05:00:00Z",
            cwd=self.dir,
        )
        self.assertEqual(r1.returncode, 0, r1.stderr)
        r2 = run(
            LOGGER, "log",
            "--phase", "figure",
            "--decision", "Picked candidate 03",
            "--why", "Clearest problem-to-solution contrast",
            "--evidence", ".paper-stack/figures/fig1/candidates/03_two_tier.svg",
            "--result", "approved",
            "--ts", "2026-12-09T06:00:00Z",
            cwd=self.dir,
        )
        self.assertEqual(r2.returncode, 0, r2.stderr)
        lines = (self.dir / ".paper-stack/decisions.tsv").read_text().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0], "ts\tphase\tdecision\twhy\tevidence\tresult")
        self.assertIn("'=Narrowed C4 to G1-G2", lines[1])
        self.assertIn("'+CI crosses zero", lines[1])
        self.assertEqual(run(LOGGER, "check", cwd=self.dir).returncode, 0)
        # Broken row fails check
        (self.dir / ".paper-stack/decisions.tsv").write_text("ts\tphase\tdecision\n2026\tbad\tonly3\n", encoding="utf-8")
        self.assertEqual(run(LOGGER, "check", cwd=self.dir).returncode, 1)


class SkillIntegrity(unittest.TestCase):
    def test_referenced_files_and_manifest_exist(self) -> None:
        manifest = json.loads((SKILL / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "paper-stack")
        skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for rel in ("workflows/architect.md", "workflows/arena.md", "workflows/interrogate.md",
                    "workflows/outline.md", "workflows/write.md", "workflows/figure.md",
                    "workflows/unslop.md", "workflows/verify.md", "workflows/review.md",
                    "workflows/reflect.md", "workflows/exemplars.md", "workflows/status.md",
                    "workflows/help.md", "workflows/setup.md",
                    "references/state-files.md", "references/hosts.md", "references/worker.md", "references/table-and-figure-patterns.md",
                    "scripts/paper_audit.py", "scripts/blind_pair.py", "scripts/log_decision.py"):
            self.assertTrue((SKILL / rel).is_file(), f"missing file: {rel}")
            if rel.startswith("workflows/"):
                self.assertIn(rel, skill_md, f"SKILL.md does not route to {rel}")




class LogicSkeletonIsolationAndAudit(Base):
    def test_lint_state_and_gate_enforce_logic_skeleton_and_zoom(self) -> None:
        self.write(
            ".paper-stack/evidence.md",
            """
            | ID | What it shows | Key numbers | Source | Conditions | Caveats |
            |---|---|---|---|---|---|
            | E1 | Gain on AUC | 84.2 ± 0.3 (n=5) | results/main.csv | test | none |
            """,
        )
        self.write("results/main.csv", "seed,auc\n1,84.2\n")
        self.write(
            ".paper-stack/claims.md",
            """
            | ID | Claim (as the authors want it) | Kind | Evidence | Status | Issue | Scope | Allowed wording | Action |
            |---|---|---|---|---|---|---|---|---|
            | C1 | Improves AUC | result | E1 | supported | - | test | as claimed | - |
            """,
        )
        self.write(
            ".paper-stack/interrogation.md",
            """
            ## 2026-12-10

            ### Scope
            Sections: all
            Claims: all
            """,
        )
        self.write(
            ".paper-stack/story-lock.md",
            """
            # Story lock
            status: proposed
            version: 1
            approved: -
            hash: -

            ## Central claim
            Core claim.

            ## Scope
            Sections: all
            Claims: all

            ## Spine
            | Step | Content | Claims |
            |---|---|---|
            | Evidence | Main result | C1 |

            ## Contributions
            1. Main contribution (C1)
            """,
        )
        lock_h = run(AUDIT, "hash", ".paper-stack/story-lock.md", cwd=self.dir).stdout.strip()
        lock_text = (self.dir / ".paper-stack/story-lock.md").read_text(encoding="utf-8")
        lock_text = lock_text.replace("status: proposed", "status: approved").replace(
            "approved: -", 'approved: 2026-12-10, v1, "Approve v1"'
        ).replace("hash: -", f"hash: {lock_h}")
        (self.dir / ".paper-stack/story-lock.md").write_text(lock_text, encoding="utf-8")

        # Broken Logic Skeleton: L4 on Introduction, empty Topic sentence, empty non-final Bridge, dangling Next
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: draft
            confirmed: -
            hash: -

            ## Sections
            | Section | Context | Content | Conclusion | Claims | Figures and tables | Budget | Max zoom | Negative constraints |
            |---|---|---|---|---|---|---|---|---|
            | Introduction | Field | Gap | Scope | C1 | Fig. 1 | 1p | L4 | No equations |

            ## Paragraphs: Introduction
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-intro-1 | Background | - | - | - | New | C1 | End1 | P-intro-99 |
            | P-intro-2 | Gap | Second claim | - | End1 | New2 | C1 | End2 | - |
            """,
        )
        self.write(
            ".paper-stack/audits/2026-12-10.md",
            """
            ### F1 [L3 · major] Missing evidence in audit
            - Location: intro.tex:10
            - Evidence: -
            """,
        )
        lint = run(AUDIT, "lint-state", "--strict", "--json", cwd=self.dir)
        self.assertEqual(lint.returncode, 1)
        msgs = "\n".join(i["message"] for i in json.loads(lint.stdout)["sections"]["lint-state"])
        self.assertIn("sets `Max zoom` to L4", msgs)
        self.assertIn("empty `Topic sentence`", msgs)
        self.assertIn("empty `Bridge`", msgs)
        self.assertIn("points `Next` to `P-intro-99`", msgs)
        self.assertIn("F1 has no checkable `- Evidence:` line", msgs)

        # Even if confirmed with valid hash, gate must fail on Logic Skeleton errors
        oh = run(AUDIT, "hash", ".paper-stack/outline.md", cwd=self.dir).stdout.strip()
        ot = (self.dir / ".paper-stack/outline.md").read_text(encoding="utf-8")
        ot = ot.replace("status: draft", "status: confirmed").replace(
            "confirmed: -", 'confirmed: 2026-12-10, v1, "Outline for v1 confirmed"'
        ).replace("hash: -", f"hash: {oh}")
        (self.dir / ".paper-stack/outline.md").write_text(ot, encoding="utf-8")
        gate_fail = run(AUDIT, "gate", "--section", "Introduction", cwd=self.dir)
        self.assertEqual(gate_fail.returncode, 1)
        self.assertIn("GATE: FAIL", gate_fail.stdout)
        self.assertIn("Max zoom", gate_fail.stdout)

        # Fix skeleton -> gate passes
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: draft
            confirmed: -
            hash: -

            ## Sections
            | Section | Context | Content | Conclusion | Claims | Figures and tables | Budget | Max zoom | Negative constraints |
            |---|---|---|---|---|---|---|---|---|
            | Introduction | Field | Gap | Scope | C1 | Fig. 1 | 1p | L3 | No equations |

            ## Paragraphs: Introduction
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-intro-1 | Background | Task X matters. | Contrast: existing methods fail under Z. | - | New | C1 | Failure under Z | P-intro-2 |
            | P-intro-2 | Gap | Existing methods assume W. | - | Failure under Z | Assumption W | C1 | Relaxing W | - |
            """,
        )
        oh2 = run(AUDIT, "hash", ".paper-stack/outline.md", cwd=self.dir).stdout.strip()
        ot2 = (self.dir / ".paper-stack/outline.md").read_text(encoding="utf-8")
        ot2 = ot2.replace("status: draft", "status: confirmed").replace(
            "confirmed: -", 'confirmed: 2026-12-10, v1, "Outline for v1 confirmed"'
        ).replace("hash: -", f"hash: {oh2}")
        (self.dir / ".paper-stack/outline.md").write_text(ot2, encoding="utf-8")
        gate_ok = run(AUDIT, "gate", "--section", "Introduction", cwd=self.dir)
        self.assertEqual(gate_ok.returncode, 0, gate_ok.stdout)
        self.assertIn("GATE: PASS", gate_ok.stdout)

    def test_pack_context_isolates_cited_claims_and_hides_raw_sources(self) -> None:
        self.write("results/main.csv", "seed,auc\n1,84.2\n")
        self.write("results/ablation_internal.csv", "seed,auc\n1,79.1\n")
        self.write(
            ".paper-stack/interrogation.md",
            """
            # Interrogation
            ## 2026-12-10
            ### Scope
            - Sections: all
            - Claims: all
            """,
        )
        self.write(
            ".paper-stack/evidence.md",
            """
            | ID | What it shows | Key numbers | Source | Conditions | Caveats |
            |---|---|---|---|---|---|
            | E1 | Main gain | 84.2 ± 0.3 (n=5) | results/main.csv | test | none |
            | E2 | Secret method ablation | 79.1 ± 0.2 (n=5) | results/ablation_internal.csv | dev | none |
            """,
        )
        self.write(
            ".paper-stack/claims.md",
            """
            | ID | Claim (as the authors want it) | Kind | Evidence | Status | Issue | Scope | Allowed wording | Action |
            |---|---|---|---|---|---|---|---|---|
            | C1 | Improves AUC on test split. | result | E1 | supported | - | test | as claimed | - |
            | C2 | Internal layer ablation detail. | method | E2 | supported | - | dev | as claimed | - |
            """,
        )
        self.write(
            ".paper-stack/story-lock.md",
            """
            # Story lock
            status: approved
            version: 1
            approved: 2026-12-10, v1, "Approve v1"
            hash: abc

            ## Scope
            - Sections: all
            - Claims: all

            ## Central claim
            Relaxing assumption W improves AUC on test split.

            ## Reader
            CVPR reviewers.

            ## Contributions
            1. Conceptual framework relaxing W (C1).

            ## Terms
            | Use | Avoid |
            |---|---|
            | temporal alignment | frame syncing |
            """,
        )
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: confirmed
            confirmed: 2026-12-10, v1, "Outline for v1 confirmed"
            hash: def

            ## Sections
            | Section | Context | Content | Conclusion | Claims | Figures and tables | Budget | Max zoom | Negative constraints |
            |---|---|---|---|---|---|---|---|---|
            | Introduction | Field | Gap | Scope | C1 | Fig. 1 | 1p | L3 | No equations or loss details |

            ## Paragraphs: Introduction
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-intro-1 | Gap | Existing models fail under Z. | Insight: relax W. | - | Gap | C1 | Assumption W | - |
            """,
        )
        lh = run(AUDIT, "hash", ".paper-stack/story-lock.md", cwd=self.dir).stdout.strip()
        lt = (self.dir / ".paper-stack/story-lock.md").read_text(encoding="utf-8").replace("hash: abc", f"hash: {lh}")
        (self.dir / ".paper-stack/story-lock.md").write_text(lt, encoding="utf-8")
        oh = run(AUDIT, "hash", ".paper-stack/outline.md", cwd=self.dir).stdout.strip()
        ot = (self.dir / ".paper-stack/outline.md").read_text(encoding="utf-8").replace("hash: def", f"hash: {oh}")
        (self.dir / ".paper-stack/outline.md").write_text(ot, encoding="utf-8")

        out_file = self.dir / ".paper-stack/briefs/introduction.md"
        res = run(AUDIT, "pack-context", "--section", "Introduction", "--out", str(out_file), cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        packet = out_file.read_text(encoding="utf-8")
        self.assertIn("# Isolated Context Packet: Introduction", packet)
        self.assertIn("Max zoom:** `L3`", packet)
        # The isolated writer sees the 5-beat funnel, not a "compress it" role.
        self.assertIn("5-beat funnel", packet)
        self.assertIn("C1", packet)
        self.assertIn("84.2", packet)
        self.assertIn("[isolated — use Key numbers only]", packet)
        self.assertNotIn("C2", packet)
        self.assertNotIn("E2", packet)
        self.assertNotIn("results/main.csv", packet)
        self.assertNotIn("ablation_internal.csv", packet)

    def test_leakage_and_flow_static_detectors(self) -> None:
        self.write(
            "intro.tex",
            r"""
            We don't use frame labels in this task!
            \cite{he2016} showed that deep networks degrade.
            We optimize $\mathcal{L}_{total}$ with AdamW and learning rate 1e-4 for 50 epochs.
            \begin{equation}
            y = W x + b
            \end{equation}
            """,
        )
        res = run(AUDIT, "leakage", "intro.tex", "--section", "Introduction", "--strict", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 1, res.stdout)
        items = json.loads(res.stdout)["checks"]["leakage"]
        msgs = "\n".join(i["message"] for i in items)
        self.assertIn("[L4-MATH]", msgs)
        self.assertIn("[L4-LOSS]", msgs)
        self.assertIn("[L4-IMPL]", msgs)
        self.assertIn("[FORMAL-CONTRACTION]", msgs)
        self.assertIn("[FORMAL-EXCLAMATION]", msgs)
        self.assertIn("[FORMAL-CITE-SUBJECT]", msgs)

        # Method section allows equations and hyperparameters (only formality warnings remain)
        res_m = run(AUDIT, "leakage", "intro.tex", "--section", "Method", "--strict", "--json", cwd=self.dir)
        self.assertEqual(res_m.returncode, 0, res_m.stdout)
        msgs_m = "\n".join(i["message"] for i in json.loads(res_m.stdout)["checks"]["leakage"])
        self.assertNotIn("[L4-MATH]", msgs_m)
        self.assertNotIn("[L4-IMPL]", msgs_m)

        # Related Work listing detection
        self.write(
            "rw.tex",
            r"""
            Smith et al. \cite{a} propose a CNN for detection.
            Jones et al. \cite{b} introduce a transformer backbone.
            Lee et al. \cite{c} present a multi-scale pyramid.
            """,
        )
        res_rw = run(AUDIT, "leakage", "rw.tex", "--section", "Related Work", "--json", cwd=self.dir)
        msgs_rw = "\n".join(i["message"] for i in json.loads(res_rw.stdout)["checks"]["leakage"])
        self.assertIn("[RW-LISTING]", msgs_rw)

        # Flow boundary & dash check
        self.write(
            "flow.tex",
            r"""
            Video surveillance generates massive unlabeled streams every day across urban intersections.
            Annotating every single frame manually requires prohibitive labor budgets and specialized experts.

            Moreover, spectral graph Laplacians govern harmonic diffusion on Riemannian manifolds --- an idea --- widely --- studied in geometry.
            Eigenvalue spectra provide compact descriptors for mesh registration across non-rigid shapes.
            """,
        )
        res_flow = run(AUDIT, "flow", "flow.tex", "--json", cwd=self.dir)
        msgs_flow = "\n".join(i["message"] for i in json.loads(res_flow.stdout)["checks"]["flow"])
        self.assertIn("[FLOW-BOUNDARY]", msgs_flow)
        self.assertIn("[FLOW-DASH]", msgs_flow)

    def test_outline_skeleton_exact_line_numbers_casing_duplicates_and_cycles(self) -> None:
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: confirmed
            confirmed: 2026-12-10, v1, "ok"
            hash: dummy

            ## Sections
            | Section | Max zoom | Negative constraints |
            |---|---|---|
            | Introduction | L4 | No math |

            ## Paragraphs: Introduction
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-intro-1 | Gap | First claim. | Bridge to P2. | - | Gap | - | Gap | P-intro-2 |
            | P-intro-2 | Fix | Second claim. | Bridge back to P1. | Gap | Fix | - | Fix | P-intro-1 |
            | P-intro-1 | Dup | - | Bridge to self. | Fix | Dup | - | Dup | P-intro-1 |
            """,
        )
        lines = (self.dir / ".paper-stack/outline.md").read_text(encoding="utf-8").splitlines()
        l4_line = next(i + 1 for i, ln in enumerate(lines) if "| Introduction | L4 |" in ln)
        dup_line = next(i + 1 for i, ln in enumerate(lines) if "| P-intro-1 | Dup |" in ln)
        p2_line = next(i + 1 for i, ln in enumerate(lines) if "| P-intro-2 | Fix |" in ln)

        res = run(AUDIT, "lint-state", "--json", cwd=self.dir)
        items = json.loads(res.stdout)["sections"]["lint-state"]
        by_msg = {i["message"]: i for i in items}

        l4_item = next(i for i in items if "sets `Max zoom` to L4" in i["message"])
        self.assertEqual(l4_item["location"], f"outline.md:{l4_line}")

        dup_item = next(i for i in items if "Duplicate paragraph ID `P-intro-1`" in i["message"])
        self.assertEqual(dup_item["location"], f"outline.md:{dup_line}")
        self.assertIn("`Introduction`", dup_item["message"])

        empty_topic = next(i for i in items if "empty `Topic sentence`" in i["message"])
        self.assertEqual(empty_topic["location"], f"outline.md:{dup_line}")
        self.assertIn("`Introduction`", empty_topic["message"])

        cycle_item = next(i for i in items if "Paragraph `Next` cycle detected" in i["message"])
        self.assertEqual(cycle_item["location"], f"outline.md:{p2_line}")
        self.assertIn("P-intro-1 -> P-intro-2 -> P-intro-1", cycle_item["message"])
        self.assertTrue(by_msg)

    def test_pack_context_enforces_gate_and_protects_out_path(self) -> None:
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: draft
            hash: -

            ## Sections
            | Section | Max zoom | Negative constraints |
            |---|---|---|
            | Introduction | L3 | No equations |

            ## Paragraphs: Introduction
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-intro-1 | Gap | Existing models fail under Z. | - | - | Gap | - | Gap | - |
            """,
        )
        # Blocked by default when gate fails
        blocked = run(AUDIT, "pack-context", "--section", "Introduction", cwd=self.dir)
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("Gate failed", blocked.stderr)

        # Allowed with explicit --allow-unconfirmed
        allowed = run(AUDIT, "pack-context", "--section", "Introduction", "--allow-unconfirmed", cwd=self.dir)
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertIn("# Isolated Context Packet: Introduction", allowed.stdout)

        # Protected state file overwrite blocked
        protected = run(
            AUDIT,
            "pack-context",
            "--section",
            "Introduction",
            "--allow-unconfirmed",
            "--out",
            ".paper-stack/outline.md",
            cwd=self.dir,
        )
        self.assertEqual(protected.returncode, 2)
        self.assertIn("protected state file", protected.stderr)

        # Symlink target blocked
        target = self.dir / "real.txt"
        target.write_text("keep", encoding="utf-8")
        link = self.dir / "brief_link.md"
        link.symlink_to(target)
        sym = run(
            AUDIT,
            "pack-context",
            "--section",
            "Introduction",
            "--allow-unconfirmed",
            "--out",
            str(link),
            cwd=self.dir,
        )
        self.assertEqual(sym.returncode, 2)
        self.assertIn("symlink", sym.stderr)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_status_tracks_latest_audit_report(self) -> None:
        self.write(".paper-stack/project.md", "- Type: paper\n- Venue and format: CVPR\n")
        self.write(".paper-stack/audits/2026-12-09-introduction.md", "# Reverse-outline audit\n")
        self.write(".paper-stack/audits/2026-12-10-introduction.md", "# Reverse-outline audit 2\n")

        res_json = run(AUDIT, "status", "--json", cwd=self.dir)
        self.assertEqual(res_json.returncode, 0, res_json.stderr)
        payload = json.loads(res_json.stdout)
        self.assertEqual(payload["latest_audit"], "2026-12-10-introduction.md")

        res_md = run(AUDIT, "status", cwd=self.dir)
        self.assertEqual(res_md.returncode, 0, res_md.stderr)
        self.assertIn("audit=2026-12-10-introduction.md", res_md.stdout)

    def test_flow_detects_connective_free_jump_and_ignores_section_openings(self) -> None:
        self.write(
            "jump.tex",
            r"""
            \section{Introduction}
            Video surveillance generates massive unlabeled streams every day across urban intersections.
            Annotating every single frame manually requires prohibitive labor budgets and specialized experts.

            Spectral graph Laplacians govern harmonic diffusion on compact Riemannian manifolds across geometry.
            Eigenvalue spectra provide compact descriptors for mesh registration across non-rigid shapes.

            \section{Method}
            Quantum annealing minimizes quadratic unconstrained binary objectives using adiabatic state evolution.
            Hardware qubits couple through programmable superconducting flux couplers on a sparse lattice.
            """,
        )
        res = run(AUDIT, "flow", "jump.tex", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        items = json.loads(res.stdout)["checks"]["flow"]
        jumps = [i for i in items if "[FLOW-JUMP]" in i["message"]]
        # Only the abrupt jump inside Introduction should trigger; the Method section opener must not.
        self.assertEqual(len(jumps), 1, items)
        self.assertEqual(jumps[0]["level"], "info")
        self.assertIn("Spectral graph Laplacians", jumps[0]["context"])


    def test_method_equation_bloat_and_boilerplate_detection(self) -> None:
        self.write(
            "method.tex",
            r"""
            We project the input features through a standard block.
            \begin{equation}
            h_1 = \mathrm{LayerNorm}(x)
            \end{equation}
            \begin{equation}
            h_2 = \mathrm{MLP}(h_1)
            \end{equation}
            \begin{equation}
            p = \mathrm{Softmax}(h_2)
            \end{equation}
            \begin{equation}
            y_1 = \mathrm{Linear}(p)
            \end{equation}
            \begin{equation}
            y_2 = \mathrm{ReLU}(y_1)
            \end{equation}
            \begin{equation}
            \mathcal{L}_{\mathrm{ours}} = \sum_{t=1}^{T} w_t \cdot \ell_{\mathrm{align}}(z_t, \hat{z}_t)
            \end{equation}
            """,
        )
        res = run(AUDIT, "leakage", "method.tex", "--section", "Method", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        items = json.loads(res.stdout)["checks"]["leakage"]
        bp = [i for i in items if "[METHOD-BOILERPLATE-EQ]" in i["message"]]
        dens = [i for i in items if "[METHOD-EQ-DENSITY]" in i["message"]]
        self.assertEqual(len(bp), 5, bp)
        self.assertEqual(len(dens), 1, dens)

        # `\sum_{j}` and `\arg\max_{k}` mark a non-standard formulation even when a subscript follows.
        self.write(
            "method_cues.tex",
            r"""
            \begin{equation}
            h = \sum_{j} \mathrm{MLP}(x_j)
            \end{equation}

            \begin{equation}
            \hat{y} = \arg\max_{k} \mathrm{Softmax}(s)_k
            \end{equation}

            \begin{equation}
            z = \mathrm{LN}(x) + \mathrm{MLP}(\mathrm{LN}(x))
            \end{equation}

            \begin{equation}
            \mathcal{L}_{\mathrm{cls}} = \mathrm{CE}(\hat{y}, y)
            \end{equation}

            \begin{equation}
            \mathcal{L} = \mathrm{CE}(\hat{y}, y) + \lambda \mathcal{L}_{\mathrm{align}}
            \end{equation}
            """,
        )
        # A standard loss named `\mathcal{L}_{cls}` is still boilerplate; a total loss that adds a new term is not.
        # Method sections under other common names get the same checks.
        for section in ("Method", "Method Overview", "Our Approach"):
            res = run(AUDIT, "leakage", "method_cues.tex", "--section", section, "--json", cwd=self.dir)
            self.assertEqual(res.returncode, 0, res.stderr)
            bp = [i for i in json.loads(res.stdout)["checks"]["leakage"] if "[METHOD-BOILERPLATE-EQ]" in i["message"]]
            self.assertEqual([i["location"] for i in bp], ["method_cues.tex:9", "method_cues.tex:13"], (section, bp))

    def test_results_number_dump_overprecision_and_no_takeaway(self) -> None:
        self.write(
            "results_bad.tex",
            r"""
            Model A gets 81.2, Model B gets 82.5, Model C gets 83.1, Model D gets 84.4, and Model E gets 85.7 on Split 1.
            On Split 2, Model A gets 71.1, Model B gets 72.3, and Model E reaches 88.432\% across all test clips.
            """,
        )
        res = run(AUDIT, "leakage", "results_bad.tex", "--section", "Results", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        msgs = "\n".join(i["message"] for i in json.loads(res.stdout)["checks"]["leakage"])
        self.assertIn("[RESULT-NUM-DUMP]", msgs)
        self.assertIn("[RESULT-OVERPRECISION]", msgs)
        self.assertIn("[RESULT-NO-TAKEAWAY]", msgs)

        self.write(
            "results_good.tex",
            r"""
            Adding temporal alignment raises AUC by +3.4 points on the crowded split (Table 1).
            Because the gain disappears on static scenes, this confirms that motion blur is the primary bottleneck.
            """,
        )
        res_ok = run(AUDIT, "leakage", "results_good.tex", "--section", "Results", "--json", cwd=self.dir)
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
        self.assertEqual(json.loads(res_ok.stdout)["checks"]["leakage"], [])

        # Digits in model names and labels are not reported values, and table cells are left to `tables`.
        self.write(
            "results_names.tex",
            r"""
            We compare ResNet-50, ViT-B/16 and ViT-L/16 backbones in Table 2 on 3 datasets.

            \begin{tabular}{lc}
            \toprule
            Method & Acc \\
            \midrule
            A & 84.231\% \\
            \bottomrule
            \end{tabular}
            """,
        )
        res_names = run(AUDIT, "leakage", "results_names.tex", "--section", "Results", "--json", cwd=self.dir)
        self.assertEqual(res_names.returncode, 0, res_names.stderr)
        self.assertEqual(json.loads(res_names.stdout)["checks"]["leakage"], [])

        # The usual over-precise sentence: 2-decimal percentages and "outperforming" in place of a takeaway.
        # A section named "Ablation Study" gets the same checks; 0.93 AUC and 32.45 dB keep their usual decimals.
        self.write(
            "results_dump.tex",
            r"""
            Our method achieves 84.23\% accuracy, outperforming Baseline A (81.47\%), Baseline B (79.82\%), and Baseline C (78.91\%).

            AUC rises from 0.91 to 0.93 and PSNR from 32.41 dB to 32.45 dB, which suggests that the gate mainly sharpens boundaries.
            """,
        )
        res_dump = run(AUDIT, "leakage", "results_dump.tex", "--section", "Ablation Study", "--json", cwd=self.dir)
        self.assertEqual(res_dump.returncode, 0, res_dump.stderr)
        found = sorted((i["location"], i["message"].split("]")[0] + "]") for i in json.loads(res_dump.stdout)["checks"]["leakage"])
        self.assertEqual(
            found,
            [("results_dump.tex:1", "[RESULT-NO-TAKEAWAY]")] + [("results_dump.tex:1", "[RESULT-OVERPRECISION]")] * 4,
        )

        # Setup paragraphs and table floats list settings and cells, not results to interpret;
        # a sentence that merely starts with "Training" is still results prose.
        self.write(
            "results_setup.tex",
            r"""
            \paragraph{Setup.} All models are trained for 80 epochs on 2,400 images with batch size 16 and 5 seeds.

            \begin{table}[t]
            \caption{mIoU over 5 seeds at 2 resolutions, 3 splits and 4 noise levels.}
            \begin{tabular}{lc}
            \toprule
            Method & mIoU $\uparrow$ \\
            \midrule
            A & 38.4 \\
            B & 41.2 \\
            C & 43.0 \\
            D & \textbf{44.1} \\
            \bottomrule
            \end{tabular}
            \end{table}

            Training with the augmentation gives 41.2 mIoU at night, 47.9 at dusk, 61.0 by day and 52.3 on average.
            """,
        )
        res_setup = run(AUDIT, "leakage", "results_setup.tex", "--section", "Experiments", "--json", cwd=self.dir)
        self.assertEqual(res_setup.returncode, 0, res_setup.stderr)
        setup_found = [(i["location"], i["message"].split("]")[0] + "]") for i in json.loads(res_setup.stdout)["checks"]["leakage"]]
        self.assertEqual(setup_found, [("results_setup.tex:17", "[RESULT-NO-TAKEAWAY]")])

        # Everything under a setup heading is setup, down to its own sub-subsections, until the next
        # heading of the same or a higher level. A section named like a setup heading gets no results checks.
        self.write(
            "results_setup_sub.tex",
            r"""
            \section{Experiments}
            \subsection{Experimental Setup}\label{sec:setup}
            We use 3 datasets with 2,400, 1,200 and 800 images, a batch size of 16, 80 epochs and 5 seeds for every run.

            \subsubsection{Backbone}
            The encoder has 4 stages with 64, 128, 256 and 512 channels and 2 heads.

            \subsection{Main Results}
            Our method reaches 41.2 mIoU at night, 47.9 at dusk, 61.0 by day and 52.3 on average.
            """,
        )
        res_sub = run(AUDIT, "leakage", "results_setup_sub.tex", "--section", "Experiments", "--json", cwd=self.dir)
        self.assertEqual(res_sub.returncode, 0, res_sub.stderr)
        sub_found = [(i["location"], i["message"].split("]")[0] + "]") for i in json.loads(res_sub.stdout)["checks"]["leakage"]]
        self.assertEqual(sub_found, [("results_setup_sub.tex:9", "[RESULT-NO-TAKEAWAY]")])
        res_named = run(AUDIT, "leakage", "results_dump.tex", "--section", "Experimental Setup", "--json", cwd=self.dir)
        self.assertEqual(res_named.returncode, 0, res_named.stderr)
        self.assertEqual(json.loads(res_named.stdout)["checks"]["leakage"], [])

    def test_tables_static_craftsmanship_linter(self) -> None:
        self.write(
            "bad_table.tex",
            r"""
            \begin{table}[t]
            \centering
            \caption{Ablation study.}
            \begin{tabular}{|l|c|c|}
            \hline
            Method & Acc & AP \\
            \hline
            Baseline & 84.6 & 71.2 \\
            w/o Module A & 85.412 & 72.1 \\
            w/o Module B & 86.9 & 72.85 \\
            Ours + Module C & 89.1 & 75.6 \\
            \hline
            \end{tabular}
            \end{table}
            """,
        )
        res = run(AUDIT, "tables", "bad_table.tex", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        msgs = "\n".join(i["message"] for i in json.loads(res.stdout)["checks"]["tables"])
        self.assertIn("[TABLE-VRULE]", msgs)
        self.assertIn("[TABLE-HLINE]", msgs)
        self.assertIn("[TABLE-NO-ARROW]", msgs)
        self.assertIn("[TABLE-NO-HIGHLIGHT]", msgs)
        self.assertIn("[TABLE-PRECISION]", msgs)
        self.assertIn("[TABLE-ABLATION-VERBOSE]", msgs)
        self.assertIn("[TABLE-WEAK-CAPTION]", msgs)

        self.write(
            "good_table.tex",
            r"""
            \begin{table}[t]
            \centering
            \caption{\textbf{Component ablation on Benchmark-X (val).} Combining A and B adds +3.8 Acc over baseline; default setting is shaded in gray.}
            \begin{tabular}{ccccc}
            \toprule
            A & B & C & Acc ($\uparrow$) & AP ($\uparrow$) \\
            \midrule
                       &            &            & 84.6 & 71.2 \\
            \checkmark &            &            & 86.9 & 72.8 \\
            \checkmark & \checkmark &            & \underline{88.4} & \underline{74.0} \\
            \rowcolor{gray!12}
            \checkmark & \checkmark & \checkmark & \textbf{89.1} & \textbf{75.6} \\
            \bottomrule
            \end{tabular}
            \end{table}
            """,
        )
        res_ok = run(AUDIT, "tables", "good_table.tex", "--json", cwd=self.dir)
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
        self.assertEqual(json.loads(res_ok.stdout)["checks"]["tables"], [])

        # Column specs with nested braces (`@{}`, `p{2cm}`) or a position argument are read whole.
        self.write(
            "nested_specs.tex",
            r"""
            \begin{tabular}{@{}l|cc@{}}
            \toprule
            Method & Acc $\uparrow$ & AP $\uparrow$ \\
            \bottomrule
            \end{tabular}

            \begin{tabular}[t]{l|c}
            \hline
            Method & Acc $\uparrow$ \\
            \hline
            \end{tabular}

            \begin{tabular}{lp{2cm}|c}
            \toprule
            Method & Note & Acc $\uparrow$ \\
            \bottomrule
            \end{tabular}
            """,
        )
        res_nested = run(AUDIT, "tables", "nested_specs.tex", "--json", cwd=self.dir)
        self.assertEqual(res_nested.returncode, 0, res_nested.stderr)
        nested = json.loads(res_nested.stdout)["checks"]["tables"]
        self.assertEqual(
            sorted((i["location"], i["message"].split("]")[0] + "]") for i in nested),
            [
                ("nested_specs.tex:1", "[TABLE-VRULE]"),
                ("nested_specs.tex:13", "[TABLE-VRULE]"),
                ("nested_specs.tex:7", "[TABLE-HLINE]"),
                ("nested_specs.tex:7", "[TABLE-VRULE]"),
            ],
        )

        # Baseline / w/o A / w/o B / Ours is already worth a \checkmark matrix.
        self.write(
            "two_wo_rows.tex",
            r"""
            \begin{tabular}{lc}
            \toprule
            Method & Acc $\uparrow$ \\
            \midrule
            Baseline & 80.4 \\
            w/o gate & 82.1 \\
            w/o temporal loss & 82.9 \\
            Ours & \textbf{84.2} \\
            \bottomrule
            \end{tabular}
            """,
        )
        res_wo = run(AUDIT, "tables", "two_wo_rows.tex", "--json", cwd=self.dir)
        self.assertEqual(res_wo.returncode, 0, res_wo.stderr)
        wo_items = json.loads(res_wo.stdout)["checks"]["tables"]
        self.assertEqual([i["message"].split("]")[0] + "]" for i in wo_items], ["[TABLE-ABLATION-VERBOSE]"], wo_items)

        # Real-world LaTeX: row spacing after `\\`, nested decorations in a cell, and nested braces in a caption.
        self.write(
            "edge_cases.tex",
            r"""
            \begin{tabular}{lc}
            \toprule
            Method & Acc $\uparrow$ \\[2pt]
            Baseline & 80.4 \\[2pt]
            w/o Module A & 82.1 \\*[1pt]
            w/o Module B & 82.9 \\ [2pt]
            Ours & \textbf{84.2} \\
            \bottomrule
            \end{tabular}

            \begin{tabular}{lc}
            \toprule
            Method & Acc $\uparrow$ \\
            \midrule
            A & 84.1 \\
            B & 85.0 \\
            Ours & \textbf{89.123 \textcolor{teal}{(+4.5)}} \\
            \bottomrule
            \end{tabular}

            \begin{table}[t]
            \caption{\textbf{Ablation on $\text{AUC}_{\text{frame}}$.}}
            \begin{tabular}{lc}
            \toprule
            Method & AUC $\uparrow$ \\
            \midrule
            A & \textbf{84.1} \\
            \bottomrule
            \end{tabular}
            \end{table}
            """,
        )
        res_edge = run(AUDIT, "tables", "edge_cases.tex", "--json", cwd=self.dir)
        self.assertEqual(res_edge.returncode, 0, res_edge.stderr)
        edge = sorted((i["location"], i["message"].split("]")[0] + "]") for i in json.loads(res_edge.stdout)["checks"]["tables"])
        self.assertEqual(
            edge,
            [
                ("edge_cases.tex:1", "[TABLE-ABLATION-VERBOSE]"),
                ("edge_cases.tex:11", "[TABLE-PRECISION]"),
                ("edge_cases.tex:11", "[TABLE-PRECISION]"),
                ("edge_cases.tex:21", "[TABLE-WEAK-CAPTION]"),
            ],
        )


    def test_pack_context_method_and_ablation_briefs_carry_writing_rules(self) -> None:
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: draft
            hash: -

            ## Sections
            | Section | Max zoom | Negative constraints |
            |---|---|---|
            | Our Approach | L4 | - |
            | Ablation Study | L4 | - |

            ## Paragraphs: Our Approach
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-m-1 | Component | The gate weighs each frame by its motion. | - | - | Gate | - | Gate | - |

            ## Paragraphs: Ablation Study
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-a-1 | Result | Removing the gate hurts night scenes most. | - | Gate | Drop | - | Drop | - |
            """,
        )
        # "Our Approach" is a Method section: its brief carries the Method rules.
        method = run(AUDIT, "pack-context", "--section", "Our Approach", "--allow-unconfirmed", cwd=self.dir)
        self.assertEqual(method.returncode, 0, method.stderr)
        self.assertIn("1-3 core novel mechanisms", method.stdout)
        self.assertIn("standard off-the-shelf operations", method.stdout)
        ablation = run(AUDIT, "pack-context", "--section", "Ablation Study", "--allow-unconfirmed", cwd=self.dir)
        self.assertEqual(ablation.returncode, 0, ablation.stderr)
        self.assertIn("'So what?'", ablation.stdout)
        self.assertIn("1-decimal precision", ablation.stdout)

    def test_abstract_and_intro_funnel_scaffolding(self) -> None:
        # 1. Abrupt Abstract opening with "We propose..." and only 2 sentences
        self.write(
            "abrupt_abs.tex",
            "We propose a new framework called FooNet for video understanding. It reaches 89.1\\% accuracy on Benchmark-X.\n",
        )
        res = run(AUDIT, "leakage", "abrupt_abs.tex", "--section", "Abstract", "--json", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        msgs = "\n".join(i["message"] for i in json.loads(res.stdout)["checks"]["leakage"])
        self.assertIn("[ABST-NO-GROUNDING]", msgs)
        self.assertIn("[ABST-TOO-ABRUPT]", msgs)

        # 2. Well-grounded 5-beat Abstract passes cleanly
        self.write(
            "good_abs.tex",
            (
                "Detecting rare anomalies in untrimmed surveillance streams is critical for urban safety. "
                "Existing weakly supervised detectors rely on clip-level multiple instance learning. "
                "However, because short anomaly bursts are diluted by long normal segments, these models miss subtle events. "
                "We address this bottleneck by aligning temporal context before scoring candidate windows. "
                "Across two public benchmarks, our conceptual framework raises frame-level AUC by 3.4 points over strong baselines.\n"
            ),
        )
        res_ok = run(AUDIT, "leakage", "good_abs.tex", "--section", "Abstract", "--json", cwd=self.dir)
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
        self.assertEqual(json.loads(res_ok.stdout)["checks"]["leakage"], [])

        # 3. Introduction outline with only 2 paragraphs triggers [SKELETON-INTRO-JUMP] warning
        self.write(
            ".paper-stack/outline.md",
            """
            # Outline
            lock_version: 1
            status: draft
            hash: -

            ## Sections
            | Section | Max zoom | Negative constraints |
            |---|---|---|
            | Introduction | L3 | No equations |

            ## Paragraphs: Introduction
            | ID | Role | Topic sentence | Bridge | Given | New | Claims and evidence | Ends with | Next |
            |---|---|---|---|---|---|---|---|---|
            | P-intro-1 | Topic | Task X is important. | Jump to our method. | - | Topic | - | Topic | P-intro-2 |
            | P-intro-2 | Method | We propose FooNet. | - | Topic | FooNet | - | FooNet | - |
            """,
        )
        lint = run(AUDIT, "lint-state", "--json", cwd=self.dir)
        l_msgs = "\n".join(i["message"] for i in json.loads(lint.stdout)["sections"]["lint-state"])
        self.assertIn("[SKELETON-INTRO-JUMP]", l_msgs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
