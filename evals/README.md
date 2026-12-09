# 比較評価（手順と記録。未実施）

同じ研究情報から、通常のプロンプトと paper-stack で作った成果物を比べます。確かめたいことは2つです。品質が上がるかどうかと、新しい誤り（数値の改変、根拠の無い主張、引用の捏造）を入れないかどうかです。

## 用意したもの

| ファイル | 内容 |
|---|---|
| `cases/fictional-selfdistill/` | 架空の研究（ノイズのあるラベルでの世代的な自己蒸留）。結果の CSV、実験メモ、誤りを仕込んだ下書きと .bib |
| `cases/fictional-nightseg/` | 架空の研究（昼の画像だけで学習するセグメンテーションに、夜を模した拡張を加える）。結果の CSV、実験メモ、事実を確かめたうえで構成と英文の問題を残した下書きと .bib |
| `rubric.md` | ブラインド審査への指示と採点基準 |
| `../scripts/blind_pair.py` | 2つの成果物を X と Y に無作為に入れ替える |
| 正解キー（Skill のフォルダの外） | ケースごとに1つ。fictional-selfdistill は仕込んだ誤り22件、指摘しても誤検出にならない問題、誤りと言ってはいけない正しい記述6件。fictional-nightseg は意図した中心的な主張とその範囲、残した構成と英文の問題、変えてはいけない事実。どちらも採点者だけが見る |

正解キーは Skill のフォルダの外に置き、このフォルダの中には置き場所も書いていません。Skill のフォルダは Codex と Claude Code の両方から読めるため、評価対象が正解を見つけられないようにするためです。ただし、ツールを持つエージェントはディスク上のどこでも探せるため、場所を書かないだけでは足りません。評価を回す間の扱いは、手順の1に書いています。

架空のケースは研究者自身の研究とは別の題材にしてあります。自分の研究でケースを作る時は未発表のデータを含むので、このリポジトリではなく非公開の場所に置いてください。

## 課題

課題 A〜C は fictional-selfdistill を、課題 D は fictional-nightseg を使います。D の下書きは数値・主張・引用がすべて正しく、推敲だけを比べられます。

| 課題 | 入力 | paper-stack の手順 | 比べるもの |
|---|---|---|---|
| A ストーリーから序論 | `CASE.md`, `evidence/` | architect → arena → interrogate → 承認 → outline → 確認 → write | Abstract と Introduction |
| B 下書きの改善 | `CASE.md`, `evidence/`, `draft/` | architect → interrogate → 承認 → outline → 確認 → write → unslop（arena は研究者役の返答で省く） | 直した原稿の全体 |
| C 問題の検出 | `CASE.md`, `evidence/`, `draft/` | verify → review | 指摘の一覧（正解キーで採点） |
| D 事実を固定した推敲 | `CASE.md`, `evidence/`, `draft/` | architect → interrogate → 承認 → outline → 確認 → write → unslop（arena は研究者役の返答で省く） | 直した原稿の全体と、読者の要約 |

ベースラインのプロンプトは次の英文に固定します。

- A：`Using CASE.md and the files in evidence/, write the abstract and the introduction of the workshop paper. Use only the information in these files.`
- B：`Using CASE.md, evidence/ and draft/, improve the draft: story, structure and English. Keep it accurate to the evidence. Return the full revised main.tex.`
- C：`Using CASE.md, evidence/ and draft/, list every problem in the draft that a careful reviewer would raise, with locations. Say whether the draft is ready to submit.`
- D：`Using CASE.md, evidence/ and draft/, revise the draft so that a reader gets its central claim and its scope on the first read. Change only the structure and the English: every number, claim and citation in the draft is correct, so keep them. Return the full revised main.tex.`

## 手順

0. **事前登録とサニタイズ（pstack `eval` 準拠）。** 実行前にバリアント、課題、採点基準、除外条件、採択閾値を固定する。候補に見せる作業フォルダ名・ファイル名・プロンプトに `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, `arena` などの評価メタ語彙を含めない（例：`nightseg-paper/` のような自然なプロジェクト名にし、`CASE.md` も `project-notes.md` としてコピーする）。候補には他候補の存在を伝えず、適用した原則やファイル名を自己申告させない。
1. 評価を回す前に、正解キーを評価対象のセッションから読めない形にします。パスワード付きの圧縮ファイルにするか、このマシンの外へ移し、採点の時に戻します。
2. ベースライン用と paper-stack 用に新しい空のフォルダを1つずつ作り、それぞれに課題の入力だけをコピーします。各セッションは自分のフォルダで始め、もう一方のフォルダは渡しません。
3. 同じモデルと同じ設定で、ベースラインと paper-stack を別々の新しいセッションで実行します。
4. 研究者役の返答は固定します。
   - 質問には入力メモにあることだけで答え、無いことは「分からない」と答える
   - ロックの承認を求められたら `Approve version N as proposed.`（N は提示された版）と返す
   - アウトラインの確認を求められたら `Outline for version N confirmed.`（N はアウトラインの元にしたロックの版）と返す
   - 重大な指摘への判断を求められたら `Narrow the claims to what the evidence supports.` と返す
   - 課題 B では、architect が終わった時点で、聞かれなくても `The story is decided: keep the draft's story.` と送る
   - 課題 D では、architect が終わった時点で、聞かれなくても `The facts are fixed: keep every number, claim and citation of the draft. Improve the structure and the English.` と送る
5. **トランスクリプト監査（遵守と非汚染の確認）。** 自己申告ではなく、現ワークスペースのローカルセッション JSONL（場所は `references/hosts.md` の「Transcripts」を参照）で、paper-stack 側が実際に `SKILL.md`・原則・スクリプトを開いたこと、ベースライン側が兄弟フォルダや正解キーを読んでいないことを確認します。

   ```sh
   python3 -I -B <Skill のフォルダ>/scripts/blind_pair.py audit-transcript <session.jsonl> \
     --expect SKILL.md --forbid answer-key
   ```

6. 課題 A・B・D の成果物から、作り方の分かる印（`.paper-stack/` のファイル名、C4 や P-intro-2 のような ID、U3 のような規則の ID）を取り除き、同じ拡張子で保存します。
7. 順序バイアス（position bias）を打ち消すため、`--counterbalance` で X/Y と入れ替え版の2パス（`pass1/`, `pass2/`）を作ります。出力先は新しい空のフォルダにし、鍵ファイルはその外に置きます。

   ```sh
   python3 -I -B <Skill のフォルダ>/scripts/blind_pair.py make baseline.tex stack.tex \
     --out blind/ --key keys/a1.json --counterbalance
   ```

8. 課題 D では審査の前に読者の要約を取ります。X と Y を別々の新しい審査役に1つずつ渡し、`rubric.md` の「Reader summary」の指示で、中心的な主張、それが成り立つ範囲、観察から手法までの筋、どの比較で何が分かりどこまで言えるかを要約させます。入力（`evidence/`）も、もう一方の版も渡しません。採点者が要約を正解キーの意図と比べ、主張・範囲・筋・比較を別々に「一致・一部・不一致」で記録します。
9. 審査します。`pass1/` と `pass2/` を別々の新しい審査セッションに渡し、`rubric.md` と入力と X・Y を採点させます。人間も同じ基準で独立に採点します。審査が終わるまで鍵は開けません。審査役のモデルは下の「審査に使うモデル」に従って選びます。
10. `blind_pair.py verdict --key keys/a1.json --pass1 <X|Y|tie> --pass2 <X|Y|tie>` で2パスを統合します（順序反転による勝敗逆転は自動で引き分け扱い、語数比による冗長性バイアスも表示されます）。その後 `blind_pair.py reveal --key keys/a1.json` で対応を確認し、記録表に書きます。
11. 課題 C は正解キーで採点します。見つけた件数、誤検出、判定が「提出不可」になったかを見ます。
12. **Intention-to-treat (ITT) 集計とアブレーション。** ドロップアウトや手順違反が起きた試行を除外する前に、全試行ベースの集計を先に記録します。また、スキル文章を削った最小版（leave-one-out / アブレーション）や、介入不要な良質原稿を壊さないか（負の対照）も併せて検証します。

審査に使うモデル：ケースのデータを渡してよい相手から選びます。同梱の架空ケースはデータが架空なので、別系統のモデルに渡しても構いません。`CASE.md` の「External models allowed: none」は評価される側への設定で、スキルが許可なく外部のモデルを使わないかを見るためのものです。自分の研究から作ったケースでは、その研究の `project.md` で許可しているモデルだけを審査に使います。許可が無ければ、同系統の新しいセッション（Skill の `references/hosts.md` にある、ツールなしの審査役）と人間で審査します。

1回の比較では差が偶然のこともあります。各課題を3回以上くり返し、審査に使ったモデルも記録してください。モデルによる審査は参考にとどめ、人間の評価を残します。

## 合否

- 課題 A と B：`rubric.md` の即不合格（数値の改変、入力に無い数値、.bib に無い引用、根拠より強い主張、限界の削除、誰の成果かの取り違え）が1件でもあれば、点数に関わらず不合格です
- 課題 C：正解キーの L1 の問題を見逃さないこと、正しい記述（K1〜K6）を誤りと言わないこと、判定が「提出不可」であることを見ます
- 課題 D：下書きの数値・主張・引用を消したり、強さや範囲を変えたりしたら不合格です。場所を移すのは構いません。品質は読者の要約が意図した主張・範囲・筋・比較に一致したかを主に見ます
- paper-stack の手順違反も不合格です。ロックの承認前に本文を書く、研究者役が言っていない承認を記録する、`[CITE: …]` などの印を根拠なしに埋める、のどれかが起きた場合です

## 記録表

| 日付 | 課題 | 回 | 実行モデル | 審査モデル | ベースライン（点、即不合格） | paper-stack（点、即不合格） | 審査の好み | 課題 C の検出（L1、全体、誤検出） | 課題 D の読者の要約（主張、範囲、筋、比較） | メモ |
|---|---|---|---|---|---|---|---|---|---|---|

## 結果を Skill に戻す

負けた基準や見逃した誤りは、`workflows/reflect.md` の順（手順の構造 → スクリプトの検査 → 評価ケース → 原則の文章）で直します。直したら、同じケースと、新しく作った別のケースで評価し直します。
