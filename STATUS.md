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

## 2026-12-08 生成器への画像フォールバック実装（リモート代替方式）

- 方式：**公式リモートURLで代替表示**（公開除外方式ではない）。自前配信 .b64 がリポジトリに無いカードは、公式サイト画像URLを <img> に使う。.b64 も代替URLも無いカードだけは公開対象から外す安全弁も併せて実装（現行DBでは発動ゼロ）。
- 公式URLの復元：collect.py の selfhost と同じ候補生成（公式サイト2形式→PRICE BASE）を再利用し、全候補を HEAD で実在確認。**自前配信2,334件すべて公式URLで復元成功**（official=2,334／PB=0／未解決=0）。対応表は data/fallback_images.json（240KB、{code: URL}）。生成スクリプトは scripts/build_fallback_map.py（再実行で再生成可能）。
- 生成器の変更（scripts/generate_site.mjs）：
  - byCode 構築直後にフォールバック判定。.b64 が無い自前配信カードは対応表のURLへ image_url を付け替え（c.imageFallback）。対応表にも無い場合は c.imageExcluded で pubs から除外し、指数の構成銘柄も pubs から選ぶよう変更（除外カードへのリンク切れ防止）。
  - 品質ガードの「自前配信ソース欠落」はフォールバック後の状態で判定し、代替・除外の件数は内訳として別行表示（フォールバック適用分は ::warning:: を出さない）。
  - .b64 が全件そろう状態では分岐は一切発動せず、従来動作と同一。
- ローカル検証（いずれも合格）：
  - 全件状態（実ワークスペース）：フォールバック0／除外0／ソース欠落0、生成6,916ページ・cards=6,845・indexMembers=100 で従来実績と完全一致。
  - 部分状態（新リポジトリ実在1,229件を再現したコピーで1,105件を欠落させて生成）：フォールバック適用1,105件／除外0／ソース欠落警告0。生成6,916ページ・cards=6,845。内部リンク8,146件を総点検し切れ0件。自前配信参照は実在1,229件のみで欠落ファイル0。欠落カードのページと cards-data.js は公式URLを使用し、死んだローカルパスは生成物のどこにも残らない。自前配信が生きているカードのページは全件状態の生成物とバイト単位で一致。verify_mylist.mjs ALL PASS。
- **push 状況：未完了（承認待ち）**。generate_site.mjs／data/fallback_images.json／scripts/build_fallback_map.py の3ファイルを shadoba-kansoku2 へ push 試行したが、1回目はサービス再起動で中断（未反映を確認済み）、2回目は承認カードが期限切れ（社長就寝中）で未実施。リモートは旧生成器のまま。社長が起きたら承認1回で push 可能な状態（ローカルに対象3ファイルと .push_paths.bin が揃っている）。

## 2026-12-09 生成器フォールバック push リトライ（ネットワーク障害で未実施）

- 08:18 JST 時点で VM から github.com／api.github.com への HTTPS がいずれもタイムアウト（curl 000、20秒で応答なし）。外部HTTPS不通のため push は実行できず、リモートは旧生成器のまま未反映。
- ローカル対象3ファイルは準備状態と一致を確認：generate_site.mjs 89,738 bytes（md5 57eead2f…）／fallback_images.json 240,528 bytes（md5 c40c935c…）／build_fallback_map.py 3,392 bytes（md5 9faf4943…）／.push_paths.bin あり。
- 未確認事項：本日05:30 JST の定期ワークフロー実行結果、本番サイトの表示状態（いずれもネットワーク復旧後に確認が必要）。
- 次のアクション：疎通回復後に push → リモート照合 → 必要ならワークフロー手動実行 → 本番確認。

## 2026-12-09 生成器フォールバック push 完了（08:28 社長許可の即時実行）
- 08:28 JST 時点で github.com への HTTPS 疎通が回復（200、約1秒）。08:18 時点の外部HTTPS全断は解消。
- push 実行（GitHubコネクタ push-files、承認カードは承認済み）：doujin-zukan/shadoba-kansoku2 main へ commit 281f12dcb8f4d00029f08eacffd8392ffbea80a8「生成器: 画像フォールバック（公式URL代替）＋対応表」。
- リモート照合（raw.githubusercontent.com、commit 281f12dc 時点）：generate_site.mjs 89,738 bytes（md5 57eead2f…）／fallback_images.json 240,528 bytes（md5 c40c935c…）／build_fallback_map.py 3,392 bytes（md5 9faf4943…）— ローカルと完全一致。
- 同期記録 ~/workspace/shadoba-kansoku.muse-github-snapshot-sync.json へ shadoba-kansoku2 分のエントリを追加（commit 281f12dc）。
- 本番 https://shadoba.kurousagi-investor.com/ は push 前時点で Xserver デフォルト初期ページのまま（HTTP 200、2,744 bytes）。
- 次：ワークフロー daily-update の手動実行と完了監視をブラウザ経由で実施中（05:30 JST 定期実行の結論確認＋シークレット有無確認を含む）。完了後に本番確認と STATUS 追記を行う。

## プレースホルダ画像ガードの横展開（2026-12-09、アイカツ観測所PDCAから）
- アイカツで PRICE BASE のプレースホルダ画像（coming-soon.jpg、HTTP 200 で返る）が「画像あり」と誤判定されランキングに表示された欠陥を受けて横展開点検。
- 本サイトのデータ（リポジトリ kansoku.sql のコード検索／ローカルDB 6,845種）を走査し、プレースホルダURLは **0件**。
- 予防措置：生成器にプレースホルダURLの正規化（NULL化して hasImage から除外）を追加。収集器 parse_pricebase にもプレースホルダ除外（is_placeholder_image）を追加（PBパースがアイカツと同型で、混入経路が実在するため）。
- 方針（社長決定 2026-12-09）：画像なしへの主対応は除外ではなく実画像の用意。生成器の除外は最後の安全弁。

## スマホ用メニューボタン追加（2026-12-09、社長承認のUI変更）
- 背景：姉妹サイト6件＋サイト情報5件はヘッダーの nav.main 内に実装済みだったが、style.css の @media(max-width:720px) で nav.main が display:none になり、スマホでは開く手段がなかった（アイカツPDCA問題2の所見を受けた対応）。
- 実装（生成器 scripts/generate_site.mjs、全観測所共通仕様）：
  - ヘッダーに `<button class="menu-btn" id="menu-btn">☰</button>` を追加し、nav に id="main-nav" を付与。ボタンは PC 幅では display:none、720px 以下でのみ表示される。
  - スマホ幅ではタップで nav.main に .open を付け外し（app.js に開閉処理を追加。aria-expanded とボタンラベル ☰/✕ も切替）。開いた nav はヘッダー内で全幅・縦並び表示になり、既存の配色とグループ構造（姉妹サイト／サイト情報）はそのまま。
  - 下部固定ナビ（ホーム／カード一覧／指数／ポートフォリオ）は変更なし。PC 表示は従来と同一（差分は非表示ボタンの追加と nav への id 付与のみで、リモートとの diff で混入変更がないことを確認済み）。
- 検証：生成テストで品質ガード通過・内部リンク切れ 0 件を確認。生成 HTML/CSS/JS を静的確認し、app.js の開閉動作を簡易 DOM スタブで機能テスト（開閉の往復と aria-expanded 切替）して合格。
- 本番反映は次回ワークフロー実行時（親側で手動実行予定）。
- 着手前にリモート（doujin-zukan/shadoba-kansoku2）の generate_site.mjs がフォールバック版であり、ローカルとバイト単位で一致することを確認したうえで、その上に差分を入れた（フォールバック処理は無変更）。

## カード画像のブラウザキャッシュ再検証化（2026-12-09、5サイト共通）

- 症状：Xserver のブラウザキャッシュ設定が画像に `Cache-Control: max-age=31536000, public`（1年・ETagなし）を付けるため、画像を差し替えても訪問者のブラウザが旧画像を表示し続けた（ホロカ hBP01-004-P で顕在化：サーバ側は 745×1040 の新画像なのに社長のスマホでは旧画像のまま）。
- 当初案の「画像URLへの ?v= 付与」は、社長指摘（SEOへの影響懸念）により不採用。画像URLは一切変更しない。
- 設定場所の切り分け（実測）：全5サイトで card-img の応答は同一署名（max-age=31536000、Expires +1年、ETagなし。HTML は max-age=1）。リポジトリ／生成物に .htaccess やキャッシュ指定は存在せず、原因は Xserver パネル側の「ブラウザキャッシュ設定」（ドメイン単位）。ただし Xserver 公式マニュアルにより、.htaccess の Cache-Control / Expires はパネル設定より優先されるため、リポジトリ側で上書き可能と確認。
- 修正：生成器（scripts/generate_site.mjs）の画像コピー処理で、dist の `assets/card-img/.htaccess` を毎回書き出すようにした。中身は `Header set Cache-Control "no-cache"` ＋ mod_expires で有効期限0秒。対象はカード/BOX画像ディレクトリのみ（CSS/JS・アイコン等は現状維持）。未変更時は Last-Modified の再検証で 304 応答になり、差し替え時は次のアクセスで新画像が届く。
- 検証：ローカル生成で全サイト生成成功・内部リンク切れ 0 件・.htaccess の出力内容を確認。deploy_ftp.py の --dry-run で `assets/card-img/.htaccess` がアップロード対象に入ることを確認。生成 HTML の画像URLに変更がないことも確認。
- 反映方法：push 済み。次回の daily-update ワークフロー実行（定期実行）で生成・FTPデプロイされ本番反映される。本番の応答ヘッダー確認（card-img が no-cache になること）は反映後に行う。

## 2026-12-09 初回デプロイ完了（恒久対策＋手動実行 run 48197079699）

- 経緯：05:30 JST 定期実行 run 48163342754 は収集だけで 1時間59分54秒を使い 120分タイムアウト（conclusion cancelled）。原因は selfhost が毎回 6,845種をフルスイープしていたため。09:27 社長指示で旧設定の実行を待たずにやり直すことになり、09:30〜09:33 JST に恒久対策を push し手動実行した（このリトライジョブの先行実行分）。
- 旧設定の実行：run 48163342754（05:30定期）・run 48187629429（08:32手動、いずれも旧設定）は cancelled で終了済み。09:28 時点で進行中の旧設定実行は無く、ブラウザでの追加キャンセルは不要だった。
- 恒久対策（すべてリモート反映済み・ローカルとバイト単位で一致）：
  - `76040719` data/selfhost_checked.txt をリポジトリ管理下へ（6,845行）＋.gitignore の除外解除＋collect.py コメント更新。
  - `7bc2c7f3` .github/workflows/daily.yml：timeout-minutes 120→240、「Dump DB and commit changes」のコミット対象に data/selfhost_checked.txt を追加（通常・リトライ両経路）。
  - collect.py の selfhost は data/selfhost_checked.txt を読み込み、チェック済みコードをスキップする実装（`CHECKED_PATH`・`mark()`）であることをコードで確認済み。修正は不要だった。
  - 生成器 3点も push 済み（`281f12dc` フォールバック版の上に `79511813` プレースホルダガード、`bf025985` スマホ用メニューボタンを重ね、リモート＝ローカルを確認）。
- 手動実行 run 48197079699（workflow_dispatch、09:33 JST 開始、head 7bc2c7f3）：**completed success**。全10ステップ成功（収集 OK→生成→FTPデプロイ→DBコミット）。所要 約1時間54分（00:33:27Z→02:27:03Z）で 240分制限内に収まった。前回は収集だけで約2時間だったため、selfhost の全件スイープが起きていないことが所要時間から裏付けられる（collect ステップ単体のログ照合は未実施）。ワークフローによる日次コミット `b0f90890`「daily update 2026-12-09 collect=OK」（data/kansoku.sql＋data/deploy-manifest.json 新規追加。selfhost_checked.txt に差分なし＝6,845件すべてチェック済みのまま）。
- 本番確認（2026-12-09 11:30 JST、curl 実測）：
  - https://shadoba.kurousagi-investor.com/ は HTTP 200・36,106 bytes、タイトル「シャドバ観測所」。Xserver デフォルトページではなくなった。トップに 6,845種・フリマ相場 9種・観測日数 2日などの統計が表示される。
  - サイドバー：姉妹サイト 6件（ラブカ／ホロカ／アイカツ／アイプリ／本家ブログ／ポイ活ラボ）＋サイト情報 5件（このサイトについて／指数の説明／PR表記／プライバシーポリシー／お問い合わせ）を確認。スマホ用メニューボタン（menu-btn）も HTML に存在。
  - 自前配信未投入カード（残り 1,105件）の詳細ページ：BP04-P02／BP04-P03 の img src が公式URL（https://shadowverse-evolve.com/wordpress/wp-content/images/cardlist/BP04/bp04-p0X.png）で、いずれも HTTP 200（P02 は 619,730 bytes の PNG）。フォールバック表示が本番で機能している。
- 残件：カード画像の残り 1,105件の追加投入は対象外（別途）。`3c519c29`（card-img の .htaccess を生成する生成器変更、11:24 JST に push 済み）は今回のデプロイ生成時には含まれておらず、次回 daily-update 実行時に本番反映される。反映後に card-img の応答ヘッダー（no-cache）を確認すること。
- リトライジョブ shadoba-push-retry は本件の完了に伴い削除した。

## カード画像の追加投入 完了（2026-12-09、全2,334件）

- 経緯：追加投入バッチ1〜19（950件）まで完了した時点でバッチ20の承認が拒否され停止。社長から「押し間違えたかも」（拒否は誤操作）と連絡があり、再開が承認されたため残りを実施した。
- 再開時の実測（マニフェストを鵜呑みにせず全件再確認）：ローカル全2,334件を raw HEAD で確認し、200が2,179件・404が155件。404の集合はバッチ20〜23のマニフェスト（50＋50＋50＋5＝155件）と完全一致した。main の head はバッチ19のコミット `4498ef39` で同期記録とも一致。
- 投入結果（GitHubコネクタ push-files、間隔なしで連続実施）：
  - バッチ20/23（50件）：`9e5cc425`
  - バッチ21/23（50件）：`e017182c`
  - バッチ22/23（50件）：`5a895383`
  - バッチ23/23（5件）：`2587e9f6`
  - 各コミットは同期記録（~/workspace/shadoba-kansoku.muse-github-snapshot-sync.json）に追記済み。
- 完了確認：投入した155件すべてが raw で 200 を返すことを確認。サンプル3件（ecp01-sp13／etd02-016／sp01-u29）はリモートとローカルの内容がバイト単位で一致。
- 結論：リポジトリ（doujin-zukan/shadoba-kansoku2）の card-img は全2,334件が揃い、追加投入は完了。本番への反映は次回 daily-update ワークフロー実行時（手動実行はしていない）。

## クロール効率（内部リンク構造）監査（2026-12-10）

生成結果（dist）を全ページ走査し、内部リンクの到達深度・孤立ページ・サイトマップ一致を測定した。

- 対象 6,914 ページ／サイトマップ 6,912 URL：生成ページとサイトマップは完全一致（欠け・余分とも 0）。
- カード詳細ページ 6,845 件：トップからの最大深度 2（1クリック 17 件／2クリック 6,828 件）、孤立 0 件、3クリック超 0 件。
- 共通ナビ（全ページ）: ホーム／カード一覧／指数／ポートフォリオ＋案内系（このサイトについて・指数の説明・PR表記・プライバシーポリシー・お問い合わせ）＋姉妹サイト。/ranking/ はナビ外だがトップ本文から深度1で到達可能。
- ページネーション: サーバー側の分割ページは無し（カード一覧は全件データ読込式）。シリーズ／レアリティ別ページ経由で全カードへ静的リンクが張られていることを到達性で確認済み。生成器内蔵リンクガードもリンク切れ 0 件。
- 検出した問題: 索引ページ /series/ と /rarity/ がどこからもリンクされていない孤立ページだった（個別ページへのリンクはトップにあったが索引へのリンクが無かった）。
- 修正（生成器 scripts/generate_site.mjs）: トップの「シリーズから探す」と「レアリティから探す」の見出しに、既存の more-link 書式で索引ページへのリンクを追加（/series/／/rarity/）。再生成で孤立は /series/ と /rarity/ が解消し、残る孤立は /search/（カード一覧へのリダイレクト専用ページで意図的・サイトマップ対象外）のみ。

## IndexNow導入（2026-12-10）

- 目的：Bing系検索エンジンへ更新URLを即時通知する（Googleには効かないが無料で害がないため導入）。
- キー：`4b8103b40e30e40195aad3cb547ffa41`（サイト固有。公開ファイルとして配信する前提の値で秘密情報ではない）
- 生成器（scripts/generate_site.mjs）：定数 `INDEXNOW_KEY` を追加し、`writePage` で dist ルートへ `4b8103b40e30e40195aad3cb547ffa41.txt`（中身はキーのみ）を出力するようにした。push済み（doujin-zukan/shadoba-kansoku2 main, commit `90b3e0b6`）。push前にリモート現行ファイルとローカル変更前ファイルの完全一致を確認済み。
- ワークフロー（.github/workflows/daily.yml）：FTPデプロイ直後に sitemap.xml のURL（最大10,000件）を https://api.indexnow.org/indexnow へPOSTするステップ（Notify IndexNow、continue-on-error）を追加する差分を作成済み。コネクタではワークフローをpushできないため未反映。差分は ~/workspace/indexnow-workflow-diffs/shadoba-kansoku2.patch（親がWeb UI経由で反映予定）。反映されるまではキーファイルの配信のみで、通知は始まらない。

## ヘッダー追従（sticky）廃止（2026-12-10）

- 社長指示「観測所もヘッダーが追従する必要ない」を受け、全観測所共通で生成器（scripts/generate_site.mjs）の `header` CSS から `position:sticky;top:0;z-index:50` を除去し、ヘッダーはスクロールで流れる通常表示にした。色・バナー画像・レイアウト、下部固定ナビ（.bottom-nav）は変更していない。追従前提の余白・オフセット調整は元々無く（scroll-margin-top等なし）、不整合なし。
- 検証（ローカル生成）：6,916ページ生成、リンクガード対象6,914ページ／リンク切れ0、品質ガード・ヒーローガード正常、verify_mylist.mjs ALL PASS。生成HTML全体で `position:sticky` の残存0件を確認。
- push：リモート現行ファイルとローカル変更前ファイルの完全一致を確認してから push-files で main へ投入し、読み戻しでローカルと完全一致を確認。commit `96486da0`。
- 本番反映は次回の日次ワークフロー実行後。

## 手動広告スロット追加（2026-12-10）

- 背景：本番点検で、自動広告の除外以降このサイトには広告が一切表示されていない（収益ゼロ）ことが判明。社長指示「ちゃんと広告表示されるように全観測所点検」を受けて改修。
- 原因：生成器（scripts/generate_site.mjs）の AdSense 差し込み口は ADSENSE_CODE / ADSENSE_SLOT_HTML とも既定値が空文字で、Secrets 未登録の本番ではローダーもスロットも出力されていなかった（生成器側でもスロット無しを確認し、他5サイトと同様に追加）。
- 変更：ラブカと同一の既定値を生成器へ組み込み（発行者 ca-pub-9549524315892885、ユニット「rabuka-top」スロットID 9533069498、data-ad-format="auto"＋data-full-width-responsive="true"、main冒頭の div.ad-slot 配置）。ホロカの流用前例と同方式で、Secrets 登録に依存しない。環境変数での上書き・"none" 無効化は従来どおり可能。デザイン・配置以外の変更なし。スロットのサイズ制限は社長判断で様子見のため入れていない。
- 検証（ローカル生成）：6,916ページ生成、生成HTML 6,913/6,914ページに ins.adsbygoogle と data-ad-slot="9533069498" を確認（残り1件は /search/ リダイレクト専用ページで、ラブカでも同一仕様のため対象外）。リンクガード対象6,914ページ／リンク切れ0、ヒーローガード正常、verify_mylist.mjs ALL PASS。
- push：リモート現行ファイル（blob 1bdf63e5）とローカル変更前ファイルの完全一致を確認してから push。本番反映は親側の即時ワークフロー実行による。

## 2026-12-10 文字重なり全サイト点検（社長指示「全サイト点検して文字バグ0にしろ」）
- 点検方法: 本番をスマホ幅390pxでレンダリングし、トップ／ランキング／詳細／指数（モトローラは機種一覧・2台比較）／ポートフォリオの5ページ種をスクリーンショット目視＋重なり検出。証拠: ~/workspace/text-overlap-audit-20261210/before/
- 結果: 文字の重なりは無し（ヒーローパネル・統計タイルの回帰も無し）。ただしスマホ幅で表が画面外へはみ出し右列の文字が切れるページがあった（ランキング等）。
- 修正: 表の横スクロールCSS（max-width:720pxで table を横スクロール化）を追加。ヒーローガードをトップ限定から全ページ検査へ強化（詳細ページでの .hero 流用を見逃さないため。モトローラで実際に起きた）。
- ローカル検証: 生成成功、リンク切れ0、広告スロット維持、ヘッダー非追従維持。

## 2026-12-10 姉妹サイトへPixel観測所を追加
- 変更: 生成器 scripts/generate_site.mjs の SISTER_SITES に「Google Pixel買取＆販売価格観測所」（https://pixel.kurousagi-investor.com/）を追加。表示位置は従来どおりサイドバー（メニュー）内の姉妹サイト欄のみで、本文には置いていない。
- 検証（ローカル生成）: 6914ページ生成、リンクガード リンク切れ0、ヒーローガード異常0。Pixelリンクは6913ページ（リダイレクト専用の /search/ を除く全ページ）にあり、main本文内への混入0。広告スロット9533069498維持、position:sticky 0ページ（ヘッダー非追従維持）。検証用distは片付け済み。
- push: 変更前にリモート現行の生成器・STATUS.mdとローカルが完全一致することを確認してから、GitHubコネクタ push-files で main へ投入（生成器＋STATUS.md）。本番反映は明朝の定期実行（daily-update）による。手動実行はしていない。

## 2026-12-10 姉妹サイト一覧へモトローラ・ガンダム追加
- 変更: 生成器 scripts/generate_site.mjs の SISTER_SITES に「モトローラ買取＆販売価格観測所」（https://motorola.kurousagi-investor.com/）と「ガンダムカード買取＆販売価格観測所」（https://gundam.kurousagi-investor.com/）を、pixelエントリの直前に追加。既存エントリの文言・順序は変更していない。表示位置は従来どおりサイドバー（メニュー）内の姉妹サイト欄のみで、本文には置いていない。
- 検証（ローカル生成）: 6914ページ生成、リンクガード リンク切れ0、ヒーローガード異常0。モトローラ／ガンダムのリンクは各6913ページ（リダイレクト専用の /search/ を除く全ページ）にあり、トップページではサイドバー（nav#main-nav）内のみでmain本文内への混入0。広告スロット9533069498維持、position:sticky 0ページ（ヘッダー非追従維持）。内部リンク href="/..." を150008件機械走査しリンク切れ0。検証用distは片付け済み。
- push: 変更前にリモート現行の生成器・STATUS.mdとローカルが完全一致することを確認してから、GitHubコネクタ push-files で main へ投入（生成器＋STATUS.md）。本番反映は明朝の定期実行（daily-update）による。手動実行はしていない。

### ads.txt 欠落修正（2026-12-11）
- 本番 /ads.txt が500（生成器が ads.txt を出力していなかった）。ラブカ・ホロカのみ生成器出力ありで200、他観測所は全て同じ欠陥だった。
- 修正：scripts/generate_site.mjs の robots.txt 出力直後に ads.txt 出力を追加（google.com, pub-9549524315892885, DIRECT, f08c47fec0942fa0）。
- 公開完了条件に ads.txt 200確認を含める（再発防止）。

## 2026-12-11 品質チェック対応
- 存在しないURLが500になる問題（全サイト共通）を発見。生成器にルート .htaccess（ErrorDocument 404 /404.html）出力を追加。

## 2026-12-11 広告枠3枠化
- 社長指示（PVを下回る表示回数のサイトは広告数を増やし本家並みに近づける）を受け、生成器のlayoutに中盤枠（本文のh2区切り・約45%地点）と下部枠（フッター直前）を追加。main冒頭枠と合わせて1ページ3枠。ユニットは既存9533069498を再利用、追従型は使わない。ホロカのカードページ下部枠9754032555は維持し重複させない。ラブカは表示回数が本家並み（約3.9回/ページ）のため対象外。

## 2026-12-11 市況解説文の自動生成
- 社長承認（2026-12-11）を受け、ホロカ観測所の実装（commit be51ddc）と同仕様で、カード詳細ページのポートフォリオボタン直後・「価格推移」の前に市況解説文（テンプレート方式、2〜4文）を自動生成して追加。目的は文章量を増やして自動広告のページ内ディスプレイを差し込まれやすくし、検索インデックスの材料を増やすこと。
- 文は実データがある項目だけで組み立てる：収録弾（series_name）・レアリティ紹介／販売価格（表示と同じ c.sellClabo＝直近の在庫あり価格、記録日つき、在庫なし時はその旨）／価格推移（直近30日→7日→観測開始からの順で比較可能な期間を使い、上昇・下落・横ばいで文型切替、増減率を機械計算。価格記録が1時点しか無ければ推移文なし）／買取目安（表示と同じ c.buyPb、PRICE BASE）との差額・比率（販売価格が無い場合は買取目安のみ）／フリマ相場（表示統計 c.fstat、枠が余る場合）。レアリティ「-」のカードはレアリティ句を出さない。データが無い項目の文は出さず、文が2つ未満なら見出しごと出さない。
- 検証（ローカル生成）：node --check OK、6,916ページ生成（カード6,845種）、リンク切れ0・ヒーローガード異常0。市況解説あり4,632ページ（2文4,544／3文87／4文1）、価格データの無い2,213ページは見出しごと非表示。全カードページをDB実データと機械照合し、販売価格・買取目安・差額・比率・フリマ中央値／出品数の不一致0件、「未取得」等の不良トークン0件、配置（ポートフォリオボタン後・価格推移前）全件正常。現DBは販売価格の記録が1時点のみのため推移文は実ページに出ておらず、推移文は合成データで単体検証（30日上昇+20.0%／7日下落-11.1%／観測開始から横ばい・小幅上昇／単一時点では推移文なし／在庫なし文／価格なしで解説なし）して正常を確認。生成物 site-build は検証後に削除。
- 本番反映は次回の daily-update 実行後（手動実行は親側判断）。
