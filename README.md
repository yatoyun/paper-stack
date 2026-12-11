# Paper Stack v0.4.0

コンピュータビジョン・機械学習の論文と修士論文の品質を上げるための Skill です。Claude Code・Codex・Cursor・Antigravity などで、同じ1つのフォルダを使います。AI に論文を自動で書かせるのではなく、主張と根拠の対応、ストーリー、論理骨格（Logic Skeleton）、コンテキスト遮断付き執筆、別コンテキストでの逆アウトライン監査、図版設計、英文推敲を別々の工程で設計・批判・検証します。研究者がストーリーを承認するまで、本文は書きません。プロンプトのお願いに頼らず、ハッシュゲート・コンテキストパッカー・静的チェッカーで構造品質を強制するため、使うモデルが変わっても品質が崩れにくい設計です。

pstack（cursor/plugins、MIT）の「設計・生成・批判・検証・改善を分け、可能な限り静的検査で強制する」という考え方を論文執筆に移し、新しく書きました。pstack と K-Dense-AI/scientific-agent-skills（MIT）の文章とスクリプトはコピーしていません。

## 何をするか

論文の問題を4つの層に分け、上の層から直します。主張（L1）や論理骨格・Zoom Level（L3）が揺らいでいる段落の英文（L4）は磨きません。

| 層 | 見るもの | モード |
|---|---|---|
| L1 研究の論理 | 主張、新規性、実験による裏付け | architect, interrogate, verify |
| L2 ストーリー | 中心となる1つのメッセージと、その順序 | architect, arena |
| L3 論理骨格・段落設計 | 1段落1主張（Topic sentence）、段落間 Bridge、Zoom Level 上限、Method 漏れ監査 | outline, reverse-outline |
| L4 学術英語 | コンテキスト遮断下での展開、段落間 Given-New 連結、主張の強さ、用語統一、リズム | write, unslop |

```text
研究の資料 → architect → arena → interrogate → [研究者がストーリーを承認]
           → outline [Logic Skeleton ロック] → write [コンテキスト遮断] / figure
           → reverse-outline [別コンテキスト監査] → unslop → verify → review → reflect
```

### AI執筆で論文が崩れる2大原因への構造対策（v0.3.0）

1. **本文前の論理骨格（Logic Skeleton）ロック（`outline` + `gate` + `lint-state`）**: いきなり本文を書かず、全セクションで「1段落＝1トピックセンテンス」と「段落間の接続ロジック（Bridge）」、さらにセクション別の抽象度上限（`Max zoom`: `L1`–`L4`）と禁止事項（`Negative constraints`）を確定・ハッシュロックします。`lint-state` と `gate` が空欄や参照切れ、Abstract/Intro/Related Work への `L4` 指定を静的に拒否します。
2. **コンテキスト遮断による Method 漏れ防止（`pack-context` + フレッシュワーカー）**: `paper_audit.py pack-context --section <Section>` で対象セクションに許可された情報だけを切り出したパケットを生成し、Abstract / Introduction / Related Work は Method メモや生ログを見ないフレッシュなサブエージェント（Codex では `fork_turns="none"`）で執筆します。
3. **段落間 Given-New 連結と別コンテキスト逆アウトライン監査（`flow` + `leakage` + `reverse-outline`）**: 各段落の第1文が前段落末尾の概念を引き継ぐことを強制し、生成とは別コンテキストの監査員が（著者メモを見ずに）①段落1文要約と論理飛躍、②Method 漏れ（L4）、③Related Work の論文羅列（`A did X. B did Y.`）を機械的に抽出します。
4. **Method 数式過多・Results 数値羅列・見づらい表と図の構造対策（v0.4.0：`tables` + `leakage` 拡張 + `references/table-and-figure-patterns.md`）**:
   - **Method のコア数式限定**: 番号付きディスプレイ数式は論文の核心メカニズム（1〜3本）だけに絞り、`LayerNorm` / `MLP` / `Softmax` / 標準損失などの定型処理を数式で膨らませる AI 癖を `paper_audit.py leakage --section Method` で静的検出します。
   - **Results / Ablation の「だから？」（Takeaway）強制**: 正確な数値は表に任せ、本文では差分（`+2.4 AP` 等）と仮説検証の結論を語る方針へ刷新し、1文5数値以上の数値ダンプ・小数2桁以上の百分率やスコア・解釈なしのスコア羅列を `leakage --section Results` で静的検出します。
   - **トップ会議品質の表と図の設計パターン**: 縦線なし `booktabs`、`\checkmark` 構成マトリクス型 Ablation 表、デフォルト行のグレー網掛け（MAE 流）、`↑`/`↓` 矢印、太字ハイライト、Takeaway 先出しキャプションを `references/table-and-figure-patterns.md` にまとめ、そのうち縦線・`\hline`・矢印・太字・小数桁・冗長な `w/o ...` 行・短すぎるキャプションを `paper_audit.py tables` で静的検査します。`figure` モードには新規差分だけ強調するアーキテクチャ図・ConvNeXt 型ロードマップ図・直接ラベル Pareto 図・拡大クロップ付き定性比較図を組み込みました。
   - **Abstract / Introduction の丁寧な5段階ファネル（非専門読者向けオンボーディング）**: 「L4 を書かない」ことと「説明を端折って展開が飛ぶ」ことを明確に分離し、①トピックと現実的重要性 → ②既存パラダイムの前提 → ③具体的な失敗と原理的原因 → ④核心的着眼点（Insight）→ ⑤提案の概念設計と成果、の5段階を丁寧に辿る契約へ強化しました。2〜3段落で飛びがちな Introduction 骨格（`[SKELETON-INTRO-JUMP]`）や、第1文からいきなり `We propose...` で始まる Abstract（`[ABST-NO-GROUNDING]` / `[ABST-TOO-ABRUPT]`）を静的警告します。

どの段階からでも使える補助モード：`status`（現在状態の1画面要約）、`help`（使い方と次プロンプト案内）、`setup`（ロール別モデルと推論予算の設定）、`exemplars`（手本論文からの構造抽出）。

| モード | 内容 |
|---|---|
| architect | 結果とメモから、主張と根拠の表（Claim–Evidence Matrix）と中心的主張の候補を作る。用語・位置づけが曖昧な時は隣接分野の概念も照合（reframe）し、観察から設計の理由・問い・手法・比較までの筋を書き出す |
| arena | 主役の違うストーリー案を独立したエージェントで作り、候補に見せない採点基準で比べる。1案を土台に他の案の良い所を1〜2点だけ移す |
| interrogate | 新規性・実験・論理・読者の4役（許可時は異種モデル分散）が弱点を攻撃し、根拠を示せた指摘だけを残す。同じ前提で2回落ちたら前提自体を直接検証する。研究者の判断をもとにストーリーロックの案を作る |
| outline | 承認済みのロックから、各セクションの `Max zoom` / `Negative constraints` と、1段落1主張（`Topic sentence`）＋段落間 `Bridge` の論理骨格を設計し、ハッシュロックする |
| write | `pack-context` でコンテキスト遮断したパケットとフレッシュワーカーを使い、確定骨格・段落間 Given-New・Zoom 上限を守って本文を書く。根拠の無い数値や引用は書かず、`[CITE: …]` などの印を残す。執筆直後に `leakage` / `flow` / `terms` を静的実行する |
| reverse-outline | 生成とは別コンテキストの監査員が原稿のみから①段落1文要約と論理飛躍、②Abstract/Intro/Related Work への L4 Method 漏れ、③Related Work の羅列を抽出し、`outline.md` との骨格ドリフトを照合する |
| figure | CVPR / ICLR / NeurIPS / ICCV / ECCV 級の図を目指し、文字を削って視覚だけで伝わる**構造の異なる10案**（デフォルト）を生成して研究者が選ぶ。定量プロットは結果ファイルからコードで描画し、実結果画像の捏造を禁じる |
| unslop | 意味を変えずに英文を直す。過剰主張、AI 特有の言い回し（抽象メタファー名詞や `serves as` 等を含む）、用語の揺れ、設計の意図を結果のように書いた文など17の規則（U1〜U17）を文脈で判断する |
| verify | 本文・表・図の数値・主張・引用を結果ファイルと .bib に照らし、状態整合（`lint-state`）や改訂時の波及範囲（blast radius）まで検証する |
| review | 作業ファイルを見ない「初見の査読者」が NeurIPS 4軸（Quality / Clarity / Significance / Originality）と要約一致テストで全体を評価する。その要約がロックの中心的主張と食い違えば、ストーリーが伝わっていないと判断する |
| reflect | 研究者の修正・指導教員のコメント・現ワークスペースのトランスクリプトから、2回起きた誤りを構造・スクリプト・評価ケース・文章の順に上位の仕組みで防ぎ、機械化できた古い文章ルールは削除する |
| exemplars | 研究者が選んだ論文5〜10本から、3本以上に共通する構造の特徴を抜き出す |
| status | `.paper-stack/` のゲート状態・主張件数・未解決ブロッカー・直近の判断履歴・次に打つべき1手を1画面で要約する |
| help | 作業を始めずに現在状態を確認し、質問に答えてコピペ可能な次のプロンプトとトラブル対処表を返す |
| setup | ホストで利用可能なモデルを検出し、ロール別のモデルと推論予算（large / medium / small）を設定ファイルに書き出す（未発表保護は常に `project.md` が優先） |

承認のゲート：outline と write は、`.paper-stack/story-lock.md` が承認済みの時だけ動きます。承認として記録するのは、研究者が版を指定して承認すると文章で答えた時だけです。「良さそう」のような感想、版の入っていない返事、条件付きの承認は承認に数えません。提案する時にハッシュを記録し、承認されたら日付・版・研究者の言葉を記録します。write は `claims.md` から主張の言い方を、`evidence.md` とそこに書かれた結果ファイルから数値を取るため、ハッシュはロックの本文、この2つのファイル、`evidence.md` の Source 列がパスを挙げたファイルをまとめて対象にします。Source 列に存在しないパスやフォルダがあると、`hash` はハッシュを出しません。`.paper-stack/` の中のファイルも対象ですが、ハッシュを記録する `story-lock.md` と `outline.md` は Source 列に書けません。`scripts/paper_audit.py gate` は、記録の形、版、言葉に版が入っているか、ハッシュを確かめます。承認の後でこれらのどれかが変わると（実験をやり直して結果ファイルが変わった時も）ハッシュが合わなくなり、gate は変わったファイルの名前を出します。その場合は新しい版としてもう一度承認が必要です。アウトラインの確認も同じ仕組みです。アウトラインのハッシュには作成元のロックのハッシュも含めるので、確認済みのアウトラインは、版番号が同じでも別のロックには使えません。

v0.3.0 からは、write の gate がその節の論理骨格も確かめます。`Topic sentence` が空の段落、次の段落があるのに `Bridge` が空の段落、outline.md に無い段落 ID を指す `Next`、L1〜L4 以外の `Max zoom`、Abstract・Introduction・Related Work の `Max zoom: L4` があると通しません。`Topic sentence` と `Bridge` の列が無い古い形式のアウトラインは `lint-state` の警告だけで通りますが、`Next` の参照切れは古い形式でも止まります。

ロックが対象にできるのは、最新の interrogate（日付が最も新しい回）が点検した範囲までです。interrogate は点検した節と主張の ID を回ごとに `interrogation.md` に記録し、`hash` はそれを超える範囲のロックにハッシュを出しません。最新の回に範囲の記録が無ければ、古い回の範囲は使わずに止まります。Introduction だけを点検したなら、ロックも Introduction とその主張だけになります。急いで1つの節だけ書きたい時も、ゲートは飛ばさずにこの形の「最小ロック」を作ります。ゲートは、範囲の外の節や主張を outline と write に使わせません。

## 必要な環境

- Python 3.10 以上を想定しています（macOS の Python 3.10.7 と 3.12.10 で確認）。スクリプトは標準ライブラリだけを使います
- Codex CLI（0.173 で確認）、または Claude Code / Cursor / Antigravity
- 原稿は LaTeX（.tex）か Markdown（.md）で、手元のフォルダにあること。Overleaf の場合は Git 連携などで取り出してください

## インストール

Codex は `~/.agents/skills` を、Claude Code は `~/.claude/skills` を読みます。このフォルダへのシンボリックリンクを両方に置くと、編集がそのまま両方に反映されます。

```sh
SRC="$HOME/code/skills/paper-stack"   # このフォルダの絶対パスに置き換える
for d in "$HOME/.agents/skills" "$HOME/.claude/skills"; do
  mkdir -p "$d"
  if [ -e "$d/paper-stack" ] || [ -L "$d/paper-stack" ]; then
    printf 'Already exists: %s\n' "$d/paper-stack"
  else
    ln -s "$SRC" "$d/paper-stack"
  fi
done
```

- `~/.codex/skills` には置かないでください。`~/.agents/skills` と両方にあると、同じ Skill が2つ読み込まれる可能性があります
- 1つの論文リポジトリだけで使う場合は、そのリポジトリの `.agents/skills/paper-stack`（Codex）と `.claude/skills/paper-stack`（Claude Code）に置きます
- 明示して呼び出した時だけ動きます。Claude Code では `disable-model-invocation: true`、Codex では `agents/openai.yaml` の `allow_implicit_invocation: false` で、会話の流れから自動では起動しないようにしています

## 使い方

論文プロジェクトのルート（原稿のあるフォルダ）で、モード名と依頼を書いて呼び出します。モード名を省くと、依頼の内容からモードを選び、どれを選んだかを最初に伝えます。

```text
# Claude Code
/paper-stack architect results/ と notes.md から主張と根拠の表を作って。会場は CVPR、8ページ。
/paper-stack arena
/paper-stack interrogate

# Codex
$paper-stack outline
$paper-stack write Introduction
$paper-stack reverse-outline sections/intro.tex
$paper-stack unslop sections/intro.tex
$paper-stack verify sections/ を results/main.csv と refs.bib に照らして
$paper-stack review
$paper-stack exemplars papers/ の論文から構造の特徴を抜き出して
```

### 状況別の最短ワークフロー

- **すでにドラフトがあり、論理展開や読みやすさを立て直したい場合**:
  1. `reverse-outline`（＋ `paper_audit.py leakage` / `flow` / `tables`）で因果の飛躍・Method 漏れ・数式過多・数値羅列・表の崩れを抽出（ロック不要）
  2. `architect` → `arena` → `interrogate` で主張と根拠を棚卸しし、`story-lock.md` を承認
  3. `outline`（Logic Skeleton 確定）→ `write`（`pack-context` で遮断執筆）→ `unslop`（U1〜U17）→ `verify` → `review`
- **まだ素材（実験結果・メモ）の段階から論文を組み上げる場合**:
  1. `architect` → `arena` → `interrogate` → `story-lock.md` 承認
  2. `outline` → `write` / `figure` → `reverse-outline` → `unslop` → `verify` → `review` → `reflect`
- **途中で迷ったとき・セッション再開時**: `status`（1画面で現在地と次コマンド確認）または `help`。

ロックやアウトラインを承認する時は、「v2 で確定」「Approve v2」のように版を指定して文章で答えてください。アウトラインは、元にしたロックの版で「v2 のアウトラインで確定」のように答えます。版の入っていない返事はゲートが受け付けません。エージェントには承認を選択肢ではなく文章で聞くように指示しています。

会話は日本語で構いません。原稿、主張の文言、アウトラインの役割は英語で書きます。

## 作業ファイル（`.paper-stack/`）

状態は論文プロジェクトの `.paper-stack/` に置きます。主なファイルは次のとおりです。書式は `references/state-files.md`、セクション別コンテキスト契約は `references/section-contracts.md` にまとめています。

| ファイル / フォルダ | 内容 |
|---|---|
| `project.md` | 論文の種類、会場とページ数、原稿・結果・.bib のパス、承認者、外部モデルを使ってよいか |
| `evidence.md` | 根拠の一覧（E1, E2, …） |
| `claims.md` | 主張と根拠の表（C1, C2, …）。状態は supported / to-confirm / insufficient / untested / contradicted。根拠が足りない主張には、研究者と決めた「使ってよい言い方」を書く |
| `design.md` | architect の7つの問いへの答え、中心的主張の候補、2つの骨格、arena を省くかどうか |
| `arena/` | ストーリー案、採点基準、比較の結果 |
| `interrogation.md` | 攻撃した範囲と、残った指摘（F1, F2, …） |
| `story-lock.md` | 研究者が承認したストーリー。中心的主張、範囲、骨格、貢献、用語表、承認の記録 |
| `outline.md` | 論理骨格（`Max zoom`, `Negative constraints`, `Topic sentence`, `Bridge`, `Given`, `New`, `Ends with`, `Next`） |
| `briefs/` | `paper_audit.py pack-context` が生成するセクション別コンテキスト遮断パケット |
| `audits/` | `reverse-outline` による別コンテキスト監査レポート |
| `figures/` | `figure` モードの設計ブリーフ、10案の候補、選定記録 |
| `verify/`, `reviews/` | 検証と模擬査読の報告 |
| `decisions.tsv` | 追記専用（append-only）の意思決定ログ（ロック承認、主張の格下げ、図の選定など） |
| `lessons.md` | この論文で決めた規則（機械化できたら削除） |

判断の経緯を追えるように、Git での管理をおすすめします。未発表の研究を含むので、リポジトリは非公開にしてください。

## スクリプト（静的強制エンジン）

エージェントが手順の中で使います。単独でも使えます。読むのは渡したファイルだけで、標準出力に書くだけです（`pack-context` は `--out` で指定したファイルにも書きます）。通信はしません。

```sh
SKILL="$HOME/.agents/skills/paper-stack"   # Skill を置いた場所
# 数値・引用・用語・未解決の印・言い回しの候補をまとめて点検する
python3 -I -B "$SKILL/scripts/paper_audit.py" all sections/ \
  --sources results/main.csv --bib refs.bib --lock .paper-stack/story-lock.md
# ロックが承認済みで、アウトラインが今の版と一致し、その節がロックの範囲にあって論理骨格に欠けが無いか
python3 -I -B "$SKILL/scripts/paper_audit.py" gate --section Introduction
# セクション別のコンテキスト遮断パケットを生成（Methodメモ等を物理除外）
python3 -I -B "$SKILL/scripts/paper_audit.py" pack-context --section Introduction --out .paper-stack/briefs/introduction.md
# Abstract / Intro / Related Work への L4 Method 漏れ・羅列・フォーマリティ違反を静的検出
python3 -I -B "$SKILL/scripts/paper_audit.py" leakage sections/intro.tex --section Introduction
# 段落間 Given-New 断絶・壁段落・ダッシュ過多を静的検出
python3 -I -B "$SKILL/scripts/paper_audit.py" flow sections/intro.tex
# LaTeX 表の品質検査（縦線・\hline・矢印・太字・小数桁統一・\checkmark Ablation 形式・キャプション）
python3 -I -B "$SKILL/scripts/paper_audit.py" tables sections/experiments.tex
# 試行ごとの結果表から、条件ごとの件数・平均・標準偏差と、同じ seed での差を出す
python3 -I -B "$SKILL/scripts/paper_audit.py" aggregates results/main.csv --by noise_rate --measure accuracy --compare method
# .paper-stack/ の構造整合チェック・状態要約・LaTeX 数値マクロ生成
python3 -I -B "$SKILL/scripts/paper_audit.py" lint-state --strict
python3 -I -B "$SKILL/scripts/paper_audit.py" status
python3 -I -B "$SKILL/scripts/paper_audit.py" macros results/main.csv --by noise_rate --measure accuracy --compare method
# 意思決定を追記専用 TSV に記録する
python3 -I -B "$SKILL/scripts/log_decision.py" log --phase interrogate --decision "Narrowed C4" --why "CI crosses zero" --evidence "claims.md C4; E2" --result narrowed
# 評価用：順序バイアスを打ち消す2パス（pass1 / pass2）のブラインド組を作り、判定・トランスクリプト監査を行う
python3 -I -B "$SKILL/scripts/blind_pair.py" make a.tex b.tex --out blind/ --key keys/pair1.json --counterbalance
python3 -I -B "$SKILL/scripts/blind_pair.py" verdict --key keys/pair1.json --pass1 X --pass2 Y
python3 -I -B "$SKILL/scripts/blind_pair.py" audit-transcript session.jsonl --expect SKILL.md --forbid answer-key
```

| コマンド | 出すもの |
|---|---|
| `numbers` | 本文の数値と、結果ファイルに見つかったかどうか。丸めを考えて照らし、符号も比べる（1e-3 のような科学表記も含む）。結果ファイルの割合（1以下）を100倍した値との一致は、本文の数値に % が付いていなければ警告にする。結果ファイルで % が付いた値と、列名に % がある列の値は、割合とみなさず100倍しない。百分率を100で割った値は、本文の数値が小数の時だけ照らす。CSV・TSV では、同じ条件の行の平均・標準偏差・平均の差も照らし、`--compare` を付けると対応差の 95% 信頼区間の端も照らす |
| `cites` | .bib に無い引用キー、重複したキー、DOI・arXiv ID・URL の無い項目、使っていない項目 |
| `terms` | ロックの用語表で避けると決めた言い換え |
| `placeholders` | 残っている `[CITE: …]` `[EVIDENCE: …]` `[NUMBER: …]` `\todo` など |
| `flags` | unslop の規則（U2, U3, U4, U7, U8, U9, U10, U11, U14）に当たりそうな文の候補 |
| `gate` | ストーリーロックの承認の記録・版・ハッシュと、アウトラインの確認の記録・版・ハッシュを確かめる。`--section` を付けると、その節がロックの範囲とアウトラインにあるかと、その節の論理骨格（`Topic sentence` / `Bridge` / `Next` / `Max zoom <= L3`）も確かめる。通らなければ終了コード1 |
| `pack-context` | 対象セクションに許可された情報（その節の outline 行、`Max zoom`、`Negative constraints`、ロックの中心的主張と用語表、引用している `claims.md` / `evidence.md` の行）だけを抜き出したコンテキスト遮断パケットを作る。デフォルトで `gate` を強制（確認用バイパスは `--allow-unconfirmed`）し、`--out` による `.paper-stack/` 保護ファイルやシンボリックリンクの上書きを拒否する。Abstract / Intro / Related Work では `evidence.md` の Source パスを伏せる |
| `leakage` | Abstract / Intro / Related Work への数式・損失関数・ハイパーパラメータ漏れ（L4）、Related Work の論文羅列、Conclusion / Discussion の弱い future work の締め、短縮形・感嘆符・引用主語などのフォーマリティ違反（Abstract と Introduction のディスプレイ数式はエラー、それ以外は警告）。加えて `--section Abstract` では `We propose...` で始まる第1文と4文未満の短さ、`--section Method` では定型処理の数式化と数式密度過多、`--section Results` / `Ablation` では1文5数値以上の数値ダンプ（モデル名の数字や "Table 2" は数えない）・本文で小数2桁以上の百分率・0〜100 のスコア（0.93 AUC や 32.45 dB は対象外）・解釈のない数値段落を検出する。節の名前は `pack-context` と同じ規則で判定し、`Method Overview` や `Our Approach` は Method、`Ablation Study` や `Results and Discussion` は Results として扱う。表・図の中と、`\subsection{Experimental Setup}` や `\paragraph{Setup.}` など設定の見出しの下の段落は、数値ダンプと解釈の検査から外す |
| `tables` | LaTeX 表の `booktabs` 準拠（縦線・`\hline` 禁止）、指標の `↑`/`↓` 矢印、太字ハイライト、列内の小数桁統一、冗長な `w/o ...` 行を `\checkmark` マトリクスへ促す検査、Takeaway 不足キャプションを静的検出する |
| `flow` | 段落境界の Given-New 断絶候補（前段落末尾と概念重複ゼロ＋空虚な接続副詞開始）、220語を超える壁段落、ダッシュの使いすぎ |
| `hash` | 提案する時に書き込むハッシュ。ロックは本文、`claims.md`、`evidence.md`、`evidence.md` の Source 列がパスを挙げたファイルが対象。最新の interrogate の範囲を超えるロックと、Source 列のパスがファイルでない時や `story-lock.md`・`outline.md` を挙げた時は出さない。アウトラインは本文と、作成元のロックのハッシュが対象 |
| `aggregates` | 試行ごとの結果表（CSV・TSV）から、条件ごとの件数・平均・標本標準偏差と対応差の95% CI・符号検定 p を出す |
| `lint-state` | `.paper-stack/` 全体の構造検査（`claims.md` の根拠・Allowed wording 欠落、`story-lock.md` / `outline.md` への `untested`/`contradicted`/`to-confirm` 主張混入、3本以上のスレッド、`outline.md` の論理骨格の欠け、Evidence の無い Finding。Finding は `interrogation.md`・`audits/`・`verify/`・`reviews/` が対象） |
| `status` | `.paper-stack/` のゲート合否・主張内訳・`lint-state` 件数・直近レポート・次の推奨モードを1画面で表示 |
| `macros` | 結果表（CSV・TSV）の集計から、数値ドリフトを防ぐ `numbers.tex` 用の `\newcommand` 定義を標準出力に生成 |
| `log_decision.py` | `.paper-stack/decisions.tsv` への追記専用ログ記録とフォーマット検査（タブ・改行・数式接頭辞をサニタイズ） |
| `blind_pair.py` | 比較評価用のブラインド生成（`--counterbalance` で順序入れ替え2パス）、2パス統合判定（`verdict`：順序反転を自動で引き分け扱い＋語数比表示）、トランスクリプト監査（`audit-transcript`） |

出力は候補です。「見つかった」は手がかりにすぎず、どの行の値かを確かめる必要があります。「見つからない」は、差や平均を計算した値か、本当に食い違っている値です。「符号が違う」「単位を確かめていない」「% が付いていない」と出た数値は、元の値と見比べてください。点検を通っても論文が正しいとは限りません。

## 設計の考え方

pstack の各スキルから取り入れたこと：

| pstack | このSkill | 取り入れたこと |
|---|---|---|
| architect, reframe | architect | 書く前に形の違う案を2つ描いて比べ、曖昧な概念は隣接分野の専門用語とアナロジー限界で再定義する |
| arena, exhaust-the-design-space | arena, figure | 候補に見せない採点基準、基準ごとの採点、別系統のモデルによる審査、土台への手作業の移植、図版での10案多様性探索 |
| interrogate, attack-the-premise | interrogate, review | 証拠で示せた指摘だけを残し、修正はしない。同じ前提で2回落ちたら前提自体を検証する |
| swarm | review | 節ごとに独立して点検し、結果の無い節を合格扱いにしない |
| technical-writing, unslop | write, unslop, SKILL.md | 規則に固定の ID を付け、返答自体にも迎合禁止と unslop を適用する |
| benchmark-checklist | verify, scientific-rigor | 出す文言を先に書き、条件・調整・ばらつき・算術上限・律速・失敗件数・E2E 関連性を問う |
| reflect, correct, no-prose | reflect, paper_audit.py | トランスクリプトも含め2回起きた誤りを構造・検査・評価・文章の順に防ぎ、機械化できた重複プローズを削除する |
| show-me-your-work, recall, ketchup, poteto-help | decisions.tsv, status, help | 追記専用の意思決定ログ、1画面の状態復元、返答だけで決められる判断提示、ガイドモード |
| setup-pstack, worker.md, docs/harness | setup, worker.md, hosts.md | ロール別モデル・予算設定（未発表保護優先）、ワーカー共通憲法、フレッシュ起動原則、マルチハーネス対応 |
| playbooks/eval.md | evals/, blind_pair.py | 語彙サニタイズ、順序入れ替え2パス審査（position/verbosity bias 対策）、トランスクリプト監査、ITT 集計 |
| principle-minimize-reader-load | principles/reader-load.md, figure | 問いから答えまでの距離と、読者が頭に保持する量（文章・図版の両方） |

K-Dense-AI/scientific-agent-skills からは、主張と根拠の表の状態、確かめていない引用を「未確認」のまま本文に出さない扱い、人だけが通せるゲート、査読の指摘を5項目（場所・観察・根拠・なぜ重要か・求める対応）で書く形を取り入れました。文献の一覧と、どこで使ったかは `references/sources.md` にあります。

文章の原則（`principles/storytelling.md` と `principles/academic-writing.md`）は、トップ会議とジャーナルの論文の本文を開き、実際の書き方を確かめてから書きました。主な点は次のとおりです。

- 短い CV・ML の手法論文では、筋（観察 → 設計の理由と答える問い → 手法 → その問いに答える比較）を1本、必要ならつながりのある2本にする。3本以上は工夫の寄せ集めに見える（ResNet は1本、Mask R-CNN は1つの目的の下に2本、MAE は3つの観点を1つの設計にまとめる）
- 比較には、何を同じにした対照かと、どこまで言えるかを書く。仕組みまで主張する時は、競合する説明と見分けられる対照を用意する（Mask R-CNN の RoIWarp、Santurkar らのノイズの実験）
- 結果の段落は、何を比べたかから始め、差とその意味で閉じる（ResNet、Mask R-CNN、Transformer）
- 方法の段落は、扱う対象と手順から始め、設計の理由は検証していなければ仮説として書く（ResNet、Transformer）
- 主張を限定する結果は、序論や、その結果の隣に置く（ViT、ResNet、Transformer、Mask R-CNN、Dropout）
- 設計の意図を仕組みの説明として書かない（BatchNorm と、それを検証した Santurkar ら）

序論の段落と結果の段落を直した見本は `references/rewrite-examples.md` にあります。評価のケースとは別の架空の研究で作っています。

### トップ会議の執筆論とベストペーパーの事例（v0.3.0）

v0.3.0 では従来の ResNet / Mask R-CNN / Transformer / ViT / MAE / Dropout / Mensh & Kording / Gopen & Swan / Lipton & Steinhardt に加え、以下を構造ルールと静的検査に組み込みました。出典と使った場所は `references/sources.md` にあります。

- **Ted Adelson & Bill Freeman (MIT CSAIL, CVPR Good Citizen)**: 問題→既存限界→提案解→関連研究の4段構造、読者をゲストとして扱う先回り設計、弱い「Future Work 箇条書き」での締めくくり禁止
- **Michael J. Black (MPI, 2024)**: Goal→Problem→Solution の1ストーリー原則、Method における Text＋Equation＋Figure の3方向説明、短縮形・感嘆符・引用主語の静的検出
- **Fredo Durand (MIT CSAIL)**: 伝える明瞭さ自体が科学的貢献の中核であり、構成・文章の不備は正当なリジェクト理由になる原則
- **Focal Loss / RetinaNet (Lin et al., ICCV 2017 Best Student Paper)**: 原理的原因の診断（L2）→ 単純な概念設計（L3）の直結と、Abstract への L4 実装詳細ゼロ漏れの手本
- **NeurIPS 2025 Reviewer Guidelines**: 4軸（Quality / Clarity / Significance / Originality）＋著者と一致する要約テスト

## 限界

- 品質を保証するものではありません。最終的な判断と責任は研究者にあります
- スクリプトは近似です。独自マクロの展開、`\input` の追跡、図の中の数値、PDF は扱いません。原稿はフォルダごと渡してください。相対改善率（%）のような計算値は「見つからない」と出ます
- `leakage` と `flow` は、正規表現と語の重なりで候補を出す近似です。Introduction で損失関数の名前に触れただけでも候補に出ることがあり、逆に決まった語や数式を使わない実装の詳細（層の数やチャネル数など）は見逃します
- `pack-context` が作るのは、その節に許可した情報だけをまとめたファイルです。ワーカーがほかのファイルを読むこと自体はスクリプトでは止められないため、コンテキストの遮断はワーカーが手順を守ることに頼っています
- 引用の実在はスクリプトでは確かめられません（識別子の有無を見るだけ）。実在と内容はエージェントか研究者が原典を開いて確かめます
- 新規性の判断は、研究者が渡した資料と、そのセッションで実際に開いた資料の範囲に限られます
- サブエージェントが使えない環境では、arena などの候補を1つの文脈で順に作るため、独立性が弱くなります
- Codex のサブエージェントは、指定しないと親の会話をすべて引き継ぎます。手順では `fork_turns="none"` で起動するように書いていますが、エージェントがこれを守らないと独立性が弱くなります
- 初見の査読者や審査役を別のコマンドとして動かす時、Claude Code の `claude -p --tools ""` は渡した文章しか読めません。Codex の `codex exec` は読み取り専用のサンドボックスで動きますが、ファイルの読み取りは止まりません。0.173 では、`--disable` で機能を切ってもコードを実行するツールが残りました
- 別系統のモデルを審査に使うと、未発表の研究が別の事業者に送られます。`project.md` で許可した時だけ使います
- 査読を担当している他人の原稿には使いません
- 文章層（L4）の規則は英語向けです
- 剽窃の検査、LaTeX のコンパイルはしません。図版は `figure` モードで候補設計・コード/SVG 生成・整合検証を行いますが、最終的な視認性・美観と印刷品質の確認は研究者が行います

## テストと評価

```sh
cd paper-stack
python3 -I -B tests/test_scripts.py
```

92件のユニットテスト（`paper_audit.py`、`blind_pair.py`、`log_decision.py`、およびスキル参照整合チェック）が成功することを確認しています。v0.2.0 の時点では、実装をわざと壊した143通りの版でも既存の主要テストを実行し、どの版もテストの失敗として検出されることを確かめました。v0.3.0 で加えた検査（論理骨格の検査、`pack-context`、`leakage`、`flow`）は、この確認をまだしていません。

比較評価の手順、採点基準、2つの架空の研究データは `evals/` にあります。1つは誤りを仕込んだ下書きで、もう1つは事実を確かめたうえで構成と英文の問題だけを残した下書き（推敲を比べる課題 D 用）です。正解キーは、評価対象から読めないように Skill のフォルダの外に置き、このフォルダの中には置き場所を書いていません。架空の下書きに `paper_audit.py all` を実行し、正解キーで「スクリプトで検出できる」とした誤りがすべて出ることは確認しました。推敲用の下書きでは、58個の数値がすべて資料に見つかり、引用と未解決の印にも問題が無いことを確かめました。通常のプロンプトとの比較評価はまだ行っていません。
