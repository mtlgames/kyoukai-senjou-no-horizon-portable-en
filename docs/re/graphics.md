# Text drawn as graphics

## Formats

- **GIM** (`MIG.00.1PSP`): 10,677 unique in DATA01-05 (`gim.py scan` -> `work/gim/`, `index.tsv` lists every copy;
  `tools/gim2png.py` renders them). 6,071 are battle-sprite `anim*.gim` parts (160 sampled: no text).
- **PSB** (M2 motion, version 2, header not encrypted): UI screens and effects. `tools/psb.py` reads the tree and the
  textures (verified by eye): CI4/CI8 with an RGBA palette resource, PSP swizzle (16 B x 8 rows), trailing empty
  blocks not stored.
- **TEM** (DATA06, dialogue portraits, holds TIM2): character art, no text seen (not decoded; phase-8 tour confirms).
- **PMF** movies (DATA09/10): not surveyed for burned-in text yet; check the opening in phase 8.

## Rows (all to be redrawn in English unless marked)

| Texture | Japanese text | Screen |
|---|---|---|
| DATA04 `logo1.gim` | ご注意 piracy notice | boot |
| DATA04 `logo6.gim` | ご注意 trial-version notice | trial build only (likely unused) |
| DATA04 `loading.psb` loading_part | ただいま読み込み中です | loading ticker |
| DATA04 `title.psb` title_01 | logo 境界線上のホライゾン, copyright line | title: logo kept (official English already on it, D5/D9); copyright line kept |
| DATA04 `gameover.psb` | 航行継続不能 (beside GAME OVER) | game over |
| DATA04 `keyguide.psb` | システム, 一括鑑定, 選択, 情報切替, 追加操作, 決定, 対面切替, ソート, 戻る, メニュー消去, 詳細, 外す, 編成 | button guides |
| DATA04 `system.psb` keyguide | 補助メニュー, 行動開始, メニュー消去, 選択, 決定, 戻る, 詳細, お店 | button guides |
| DATA04 `system.psb` system_test | skill tabs, 決定, 技能, 任務, job names, place names, 空, etc. | menus |
| DATA04 `maincmd.psb` UI_status | stat labels (攻撃力, 防御力, 消費MP, 回数制限, 効果時間, フェイズ, ページ, 用途, 対象, 射程, 発動, 種別, 回復, 枠) | status |
| DATA04 `maincmd.psb` calender | 停泊期間:残り, 航行中, place names, 月, 日 | calendar |
| DATA04 `maincmd.psb` option_menu | option labels (メッセージスキップ, 速度, 初期設定に戻す ...) | options |
| DATA04 `map.psb` map_part01 | 種子島, 三河, 安芸, 堺, 下関, 英国, 平戸, 讃岐 | world map |
| DATA04 `top_BN.psb` TBN_00-37 | screen-title banners (ミッション選択, パーティー編成, 獲得武器一覧, セーブ, ロード ...) | menu headers |
| DATA04 `eventcard_*.psb` event_font | 扉発見！, 宝物入手！, 宝箱発見！, 力場の障壁！, 泉発見！, スイッチ発見！, 罠の気配！ | dungeon events |
| DATA04 `eventcard_force.psb` card_1 | 障壁 | dungeon events |
| DATA04 `menuicon.pak`/`parts.pak` `ICset.gim`, `tagset.gim` | job/type icons with kanji (学 遊 白 黒 ... 戦 交 採 複), 汎用 メイン サブ, 派遣中, 受理, 執行中 | menus |
| DATA04 `fieldtag.gim` | 27 place tags (会議場, 平原, 森林, ...) | battle/mission |
| DATA04 `room_01.gim` | 戦 交 採 泉 扉 罠 宝 空 | dungeon map |
| DATA03 `battle1.gim` | 攻, 防 | battle HUD |
| DATA01 `external.pak` `gin.gim` | 間 (single glyph) | unknown |

Already English: `side_bn.psb` (place and time banners), `mission_eff_*` (COMPLETE/FAILED/RESULT), `damage.gim`.
