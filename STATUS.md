# シャドバ観測所 STATUS

## 概要
- 社長決定（2026-12-08）：Shadowverse EVOLVE（シャドウバース エボルヴ）の価格観測所を新設。
- 構成は既存4観測所（ラブカ/ホロカ/アイカツ/アイプリ）と同型。テンプレートはアイカツ観測所。
- 公開先：https://shadoba.kurousagi-investor.com（サブドメイン/FTPは社長側手続き待ち）
- リポジトリ：doujin-zukan/shadoba-kansoku
- アイコン：グレア（マナリアフレンズ）v7 で社長承認済み（2026-12-08、カード絵柄・暗い茶髪・翼あり・黄橙背景）。assets/icon/ 一式が最終版で、生成器が dist ルートへ自動配置＋内容ハッシュのキャッシュバスター付きで配信する。

## 前任からの引き継ぎ監査（2026-12-08）
- ~/workspace/shadoba-kansoku には assets/icon/*.b64 一式、icon-ai/（生成原本）、scripts/make_icon.py のみ。本体（収集器・生成器・DB・ワークフロー）は未着手だったため、本担当が構築する。
- data/ は空。STATUS.md は本ファイルが初版。

## データソース実地確認（2026-12-08 実測）

### 1. PRICE BASE シャドウバースエボルヴ買取表 … 主ソース（買取目安）
- URL：https://price-base.com/useful/shadowverse-kaitorilist（200、約1.2MB、単一ページ）
- 構造は他観測所のPBと同型（pack-section＋price-list-title/meta/price）。セクション26個＝パック単位＋「高額カード」。
- パーサ実測（2026-12-08初回収集）：849行中、型番が取れた836行を採用、うち金額明示は571行（残りは「買取中！」のみで価格なし＝アイカツPBと同パターン）、ユニーク型番793件・型番衝突ゼロ。
- 型番の取り方に2形式ある：
- meta形式（大半）: meta = "UR BP12-U05" → レアリティ＋型番。
- meta無し形式（最新弾 CP05/BP22 の2セクション、計337行）: タイトル末尾の（SSP）等がレアリティで、型番は画像ファイル名から取る（bp22-ssp01 / pb-cp05-ssp02a-<hash> / 96525-BP15_SP02 等）。a/b サフィックスは別版として実在（CP05-SSP02A/B で価格が違う）。
- 「高額カード」セクションは他セクションとの重複掲載 → パックセクション優先・高額は後回しで寄せる（アイカツと同方式）。

### 2. カードラボ販売（c-labo-online.jp）… 販売価格の主ソース
- SVE取扱あり。タイトルページ https://www.c-labo-online.jp/page/155 にパック別カテゴリ31個（BP01〜BP22、CP01〜CP05、ECP01/02、SP01、SD/ETD、PR/グッズ）。
- 商品名形式：`カード名型番`（例：ケルヌンノスBP22-SP01）。1ページ num=120。
- 取得条件はラブカで実証済みの「curl＋素のUA Mozilla/5.0＋間隔7秒」。
- 規模：カテゴリ毎に1〜3ページ（例 BP01=273件・BP02=207件）。総掲載数は初回収集中（数千件規模）。
- 在庫0は販売価格として収集しない（ラブカと同ルール。在庫0にダミー価格が付くため値でなく在庫で判定）。

### 3. カードラボ買取（c-labo-kaitori.jp）… SVE取扱なし
- 買取サイトのジャンルナビにシャドウバースエボルヴが無い。トップのSVEバナーはコメントアウトされており、リンク先 page/52 は現在OSICAのページになっている → SVE買取は終了した模様。
- よって「実買取価格」ソースは無し。買取表示は PRICE BASE の買取目安のみ（表示優先ルール上、実買取が無いので目安表示になる）。

### 4. 公式サイトカード画像（shadowverse-evolve.com）… 取得可
- 画像URLパターン：https://shadowverse-evolve.com/wordpress/wp-content/images/cardlist/<弾コード>/<型番小文字>.png
- 実測200: BP22/bp22-ssp01.png, bp22-sp01.png, bp22-u01.png, bp22-sl01.png, CP05/cp05-ssp02a.png, cp05-ssp02b.png, cp05-ld04.png
- BP01 はアンダースコア形式（BP01/bp01_001.png）。弾により - / _ の揺れがあるため両候補を試す。
- 自前配信（selfhost）の第一候補を公式画像とし、駄目なら PRICE BASE 画像にフォールバックする（アイカツ方式の転用）。

### 5. Yahoo!フリマ … 相場ソース（既存方式を流用）
- 対象は現在価格 ¥10,000 以上のカード（ラブカと同ルール）。クエリ・統計方式はアイカツ/ラブカの実証済み実装を転用する。

## 設計
- カードマスター = PRICE BASE掲載（金額明示行）∪ カードラボ販売掲載 の和集合。同定キーは型番（cards.code = 型番そのもの、例 BP22-SSP01 / CP05-SSP02A）。
- series = 弾コード（BP22 等）、series_name = 弾名（PBセクション名／カードラボカテゴリ名）。
- 価格ソース: clabo（販売・在庫つき）/ pricebase（買取目安）/ furima（相場統計＋中央値を価格記録）。
- 表示: 販売価格=カードラボ（売り切れ時は最直近の在庫あり価格＋記録日）、買取=買取目安（PRICE BASE）のみ（実買取ソースなし）、フリマ相場を併記。
- 判定・トレンドの基準履歴 baseHist: clabo → furima → pricebase（ラブカ型）。
- BOX（未開封品）は v1 では収集対象外（アイカツ生成器にBOX枠が無いため。必要なら後日追加）。

## 進捗
- [x] 現状監査 / データソース実地確認
- [x] 収集器 collect.py 実装（PRICE BASE＋カードラボ販売＋フリマ＋selfhost）。パーサ単体検証OK（PB 836行/571価格、カードラボBP22 119行）
- [x] 初回収集（buy＋furima）：2026-12-08 再実行分で完了。マスター 6,845 種（カードラボ fetched 6,660 件・価格あり 4,184 件、PRICE BASE 価格 528 件）。フリマは対象45種・41クエリ、相場成立7種。8クエリが urlopen タイムアウトで失敗し「出品なし」として記録された（翌日の日次収集で再判定される。一時的なネットワーク停滞が原因とみられる）
- [x] selfhost（画像の自前配信化）：全 6,845 件チェック完了、自前配信 2,334 件（公式画像→PB画像の順で取得、残りはカードラボ画像が生存のためリモートのまま）。SD系・一部SL等で画像が取れなかったカードはカードラボ画像を継続使用。実行が長時間で打ち切られる環境対策として collect.py に「チェック済み一覧（data/selfhost_checked.txt、リポジトリ対象外）」「50件ごとの中間コミット」「--selfhost-limit による分割実行」を追加した
- [x] ローカル生成・品質ガード（2026-12-08）：6,916 ページ生成（カード 6,845 種・41 シリーズ・18 レアリティ・指数 100 銘柄）。画像なし公開カード 0 件／センチネル価格 0 件／重複カード 0 件／自前配信ソース欠落 0 件／内部リンク切れ 0 件（6,914 ページ総点検）／マイリスト検証 ALL PASS。販売<買取目安の逆転 8 件（うち大幅 1 件：BP22-SL01 販売¥680 vs 目安¥1,400）は全て BP22 の低レアで、PB の目安が実売を上回る出典側の特性と判断（データ欠陥ではない）
- [x] 生成器 generate_site.mjs 適応（アイカツ最新版から複製しSVE化：ソース fullcomp→clabo、baseHist=clabo→furima→pricebase、指数は基準価格上位100、レアリティ/弾ソートをSVE用に、販売価格は latestPriced で直近在庫あり価格＋記録日表示）
- [x] 共通部品の複製：db_io.py / deploy_ftp.py / verify_mylist.mjs / .gitignore / adsense-code.html、rakuten_goods.json（同一アフィリエイトID・items空）
- [x] ワークフロー daily.yml 作成（.github/workflows/daily.yml：cron 30 20 UTC=05:30 JST、Node 22、DBリストア、Pillow導入、timeout 120分）
- [x] 既存4サイトの姉妹枠へシャドバ追加＋push完了（2026-12-08、リモートHEADとローカルbaseの一致をバイト単位で確認してからpush）
  - rabuka: 1b03f024 / horoka: 778fe1bf / aikatsu: 90feb372 / aipri: 316b3f6a（いずれも main、scripts/generate_site.mjs のみ）
- [x] リポジトリ doujin-zukan/shadoba-kansoku 作成済み（2026-12-08、社長側で public・空で作成。コネクタからの作成は org 404 / 個人 403 で不可だった）
- [x] リポジトリへ初回 push（コード部分）：2026-12-08、4コミットで 13 ファイルを main へ push 済み（HEAD 83c12b2e）。内訳：.gitignore / STATUS.md / adsense-code.html / scripts 一式（collect.py・db_io.py・deploy_ftp.py・generate_site.mjs・make_icon.py・rakuten_goods.json・verify_mylist.mjs）/ assets/icon の小さい3ファイル（apple-touch-icon・favicon.ico・icon-192）
- [ ] **残りのファイルはコネクタ経由では push 不可（別経路が必要）**：GitHub コネクタ CLI は --arguments-json が単一引数のため OS の MAX_ARG_STRLEN（128KB）に制限され、1 push あたり JSON 約120KB が上限。次のファイルはこの経路では送れないため、git 直接 push 等の別経路で入れること：
  - data/kansoku.sql（1.84MB）← これが無いと Actions の DB リストアが空で始まる
  - assets/icon/favicon.png.b64（492KB）/ icon-512.png.b64（492KB）/ icon-maskable-512.png.b64（534KB）
  - assets/card-img/*.b64 全 2,334 件（計 188MB、1件ずつなら理論上可能だが 2,334 回の承認呼び出しは非現実的）
  - 本 STATUS.md の最新版（リポジトリ側は push 時点の版）
- [ ] **ワークフローファイルはコネクタで push 不可（確定）**：.github/workflows/daily.yml を push_files で送ると GitHub API が 403「Resource not accessible by integration」（GitHub App に workflows 権限なし）。ファイルはローカルの .github/workflows/daily.yml に用意済みなので、ブラウザ経由（github.com の Web UI でファイル追加）で配置すること
- [ ] 社長側手続きの必要物まとめ（サブドメイン/FTP/アイコン確認）

## リポジトリ公開方針（2026-12-08 社長決定）
- 観測所リポジトリは public で作成し GitHub Actions 無料枠を無制限化する。秘密情報は GitHub Secrets 参照のみで、リポジトリ内に実値を入れない（従来どおり）。

## Xserver手続き（2026-12-08 従業員AがMacで実施）
- サブドメイン shadoba.kurousagi-investor.com を追加済み（反映待ち→最大1時間）。ドキュメントルートは他観測所と同形式の /home/kurousagi1/kurousagi-investor.com/public_html/shadoba.kurousagi-investor.com（最初に public_html/shadoba 形式で作ってしまったため削除して作り直した）。無料独自SSL「利用する」で設定。
- FTPアカウント作成完了（2026-12-08 社長がパスワード入力＋追加を実行、一覧に shadoba@kurousagi-investor.com と接続先ディレクトリを確認）：ユーザーID shadoba@kurousagi-investor.com／接続先ディレクトリ /home/kurousagi1/kurousagi-investor.com/public_html/shadoba.kurousagi-investor.com／FTP容量 0（無制限）。
- GitHub Secrets の FTP_USER は shadoba@kurousagi-investor.com。

## GitHub Secrets 登録完了（2026-12-08 14:04）
- FTP_PASSWORD：社長がスマホブラウザで登録（14:02確認）
- FTP_HOST=sv17044.xserver.jp／FTP_USER=shadoba@kurousagi-investor.com／ADSENSE_CODE=adsense-code.html相当（ca-pub-9549524315892885のローダー）：従業員Aが登録
- ADSENSE_SLOT_HTML は未登録（シャドバ専用ユニット未作成。生成器は未設定でも動作する＝アイカツ開始時と同形。ユニット作成は後日）

## 比較機能の撤去＋マイリスト→ポートフォリオ改名＋合計表示（2026-12-08、社長指示・他観測所と同日実施）

- 変更は scripts/generate_site.mjs と scripts/verify_mylist.mjs の文言のみ。収集（collect.py／DB）には一切触れていない。
- 変更1（比較撤去）：比較ページ（/compare/）の生成、メイン/ボトムナビの「比較」導線、カードページの「他のカードと比較」ボタン、aboutの比較項目を全て除去。
- 変更2（改名）：表示名のみ「マイリスト」→「ポートフォリオ」。URL /mylist/、localStorageキー shadoba-mylist、window.ShadobaMylist は互換維持。
- 変更3（合計表示）：ポートフォリオページ上部に合計パネルを追加。販売価格＝表示用 sellClabo（カードラボ販売・直近の在庫あり価格）、買取価格＝買取目安 buyPb（PRICE BASE。当サイトに実買取ソースは無いため「買取価格の合計（買取目安）」と表示）。価格が無いカードは合計に含めず件数を注記。
- 検証：収集中の本番DBには触れず、ワークスペースのコピー＋DBスナップショットで生成テストを実施。生成6,916ページ／リンクガード切れ0件／dist内に /compare 参照0件／verify_mylist.mjs ALL PASS／実データ合計テスト（両価格あり・販売のみ・買取のみ・両方なしの4件）で期待値 販売¥6,760・買取¥6,500・価格なし各2件 と描画が一致。
- push：リポジトリはまだ空のため単独pushはせず、初回スナップショットに本変更を含めて push すること（生成器は変更済み）。

## 2026-12-08 姉妹サイト/案内リンクのサイドバー移設（社長指示）
- 着手：生成器の構造を確認済み（navHtml の utilItems がメニュー相当、sisterHtml が本文枠、footerNav/出典・免責文がフッター）。案内・姉妹リンクをメニューへ移し、本文枠とフッター案内を除去する。
- 完了（生成器のローカル変更のみ。未公開のためpushしない→初回スナップショットに含めること）：
  - navHtml：既存メニュー項目（ホーム/カード一覧/指数/ポートフォリオ、ボトムナビ）の配置は不変。追加分のみポケカ相場方式のグループで実装：区切り線→小見出し「姉妹サイト」→姉妹6サイトのテキスト行→区切り線→サイト情報5件（このサイトについて/指数の説明/PR表記/プライバシーポリシー/お問い合わせ）。
  - 本文（トップ・シリーズ・レアリティ各ハブ）の姉妹サイトカード枠を廃止。フッターの案内リンク・連絡先メール・出典/免責文を廃止（出典・免責は /about/ に集約済みだったため移設作業なし）。
  - 検証：生成6,916ページ、リンク切れ0件。トップHTMLでグループ構成・本文に枠なし・フッター空・about存続を実測確認。

## 2026-12-08 大ファイル群の分割push（従業員Aサブエージェント）
- 経路：GitHubコネクタCLIの push-files（ファイルをディスクから読む方式）。1バッチ約4MB（card-img 50件）まで成功、100件（約8MB）は413で失敗するため50件単位で分割。
- 完了：data/kansoku.sql（commit 5dff3caa）／assets/icon 大ファイル3点 favicon.png.b64・icon-512.png.b64・icon-maskable-512.png.b64（d293504c）／card-img 1-50（ab3b67b2）。
- 実行中：card-img 51-2334 を /tmp/push_cardimg.sh でバッチ投入中。進捗は push.log と /tmp/shadoba-progress.txt に記録。
- 残：全card-img完了後に STATUS.md 最新版をpushし、リモートのファイル数（card-img 2,334件）と kansoku.sql サイズを照合する。
- .github/workflows/daily.yml は GitHub App 権限で push 不可のため対象外（ブラウザで別途配置）。
- 完了（2026-12-08）：card-img 全2,334件を50件×47バッチで投入完了（push.log に全バッチOK記録）。未投入だった大ファイル群（kansoku.sql／アイコン大ファイル3点／card-img 2,334件）は全て投入済み。
- 照合完了（2026-12-08）：GitHub APIツリーでリモート全件確認。card-img 2,334件（ローカルと一致）、kansoku.sql 1,841,642 bytes（ローカルと一致）、アイコン6点そろい。対象2,342ファイル全件でサイズ不一致0件。リモートHEAD=379aab3c。

## 2026-12-08 生成器の同期確認（サイドバー移設込み）
- scripts/generate_site.mjs：リモート（raw）とローカルをバイト単位で比較し完全一致（87,214 bytes、sha256 7b8997f9…）。サイドバー移設込みの最新版が既にリポジトリ側へ反映済みのため、追加pushは不要だった。
- リポジトリ不足物の最終確認（GitHub APIツリー、全2,352 blob）：data/kansoku.sql（1,841,642 bytes）✓／assets/card-img 2,334件 ✓／assets/icon 6点 ✓／scripts 7点 ✓／adsense-code.html ✓。
- 残る不足は .github/workflows/daily.yml のみ（GitHub App権限でpush不可、ブラウザ経由で配置予定）。

## 2026-12-08 移行先リポジトリ shadoba-kansoku2 への段階投入（社長指示）

- 経緯：旧リポジトリ doujin-zukan/shadoba-kansoku は GitHub 側の制御で Actions が無効化された（大量一括投入が原因の疑い）。移行先 doujin-zukan/shadoba-kansoku2 を新設し、ペースを落として段階投入した。新リポジトリの .github/workflows/daily.yml はローカルとバイト単位で一致（3,730 bytes）を確認済み、ワークフロー state は投入を通して "active" を維持（約500件ごとに API で確認）。
- 第1弾（投入済み）：scripts 7点、adsense-code.html、assets/icon 6点。
- 第2弾（投入済み）：data/kansoku.sql（1,841,642 bytes、リモートサイズ照合一致）。
- 第3弾（カード画像）：社長指示でレアリティ段階分け。**今日分＝SL・LG のみ**：SL 609件・LG 368件＝977件すべて投入完了。なお、絞り込み指示が届く前に投入済みだった混合レアリティ550件は社長指示どおりそのまま残置（内訳：- 48／BR 2／BR・プレミアム 8／GR 32／GR・プレミアム 65／LD 14／SP 4／SR 3／SR・プレミアム 14／UR 62／残りはSL・LG分）。
- **明日以降に投入する分：残り 1,105件**（内訳：- 49／BR 76／BR・プレミアム 156／GR 71／GR・プレミアム 138／PR 21／SP 143／SR 76／SR・プレミアム 188／SSP 23／UR 137／プレミアム 27）。
- 照合（GitHub APIツリー）：新リポジトリ総 blob 1,245件（daily.yml 1＋第1弾 14＋kansoku.sql 1＋card-img 1,229）。SL/LG の欠落 0件。
- 注意（生成器の挙動をコードで確認済み）：自前配信画像の .b64 がリポジトリに無い場合、公式リモートURLへのフォールバックは無い。生成器は警告（ソース欠落）を出すだけでビルドは成功するが、該当カードの画像は配信されず 404 になる。つまり、明日の残り画像が入る前にワークフローを回すと、未投入 1,105件分のカード画像が欠けた状態で公開される。先に公開する場合は DB 側の表示制御（未投入カードの公開除外または image_url のリモート戻し）が必要。
- 範囲外（未実施）：新リポジトリへのシークレット登録、ワークフロー実行。
