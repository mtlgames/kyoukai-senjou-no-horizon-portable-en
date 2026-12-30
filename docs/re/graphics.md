# Text drawn as graphics

## Formats

- **GIM** (`MIG.00.1PSP`): 10,677 unique in DATA01-05 (`gim.py scan` -> `work/gim/`, `index.tsv` lists every copy;
  `tools/gim2png.py` renders them). 6,071 are battle-sprite `anim*.gim` parts (160 sampled: no text).
- **PSB** (M2 motion, version 2, header not encrypted): UI screens and effects. `tools/psb.py` reads the tree and the
  textures (verified by eye): CI4/CI8 with an RGBA palette resource, PSP swizzle (16 B x 8 rows), trailing empty
  blocks not stored.
- **Battle plates**, 512x320, two stored forms of the same two sheets: `DATA03/ssn_01.gim`, `spn_01.gim` (idx8,
  linear; high nibble is 15 everywhere, the low nibble is the glyph coverage, the embedded palette renders solid white)
  and `DATA04/ssn_01.bco`, `spn_01.bco` (`BCO `, u32 width, height, 16-byte header, 16 RGBA entries, then linear 4bpp,
  low nibble first; matches the GIM mask to 4/255 on average). Which the game loads is unverified: redraw both.
- **TEM** (DATA06, dialogue portraits: `Tb` small, `Tn` middle, `Tu` large, `Tf` face; character, costume, attribute letter):
  tables of face parts, then a TIM2 picture of the body (8-bit pixels, 256 RGBA colours with rows 1 and 2 of 4 swapped,
  alpha 0-128). `tools/gfx.py` reads and writes the body; the face parts are not decoded.
- **PMF** movies: DATA09 is the opening (89.7 s). A look at one frame a second shows only the game logo, which already has
  its English line. DATA10 is the ending (6,730 frames at 29.97 fps) with the credits, see Credits below.

## Pipeline

`tools/gfx.py` (`decode`, `encode`, `members`, `check`; texture-id syntax in its docstring). State per row:
`gfx/rows.tsv`; strings and redraw rects: `gfx/<group>.tsv`; group split: `work/gfx/<group>.txt`; agent brief:
`docs/graphics-brief.md`. Ids below are relative to `work/unpacked`. Identical copies of a texture under other names
or archives are found and written by `members` (one row per distinct texture).

## Rows

`check` reads the first column (texture ids) and whether the last column starts with `keep`.

### UI

| Texture | Japanese text | Screen / verdict |
|---|---|---|
| `DATA04/logo1.gim` | ご注意 piracy notice | boot |
| `DATA04/logo6.gim` | ご注意 trial-version notice | keep (trial build only, unused) |
| `DATA04/loading.psb:loading_part` | ただいま読み込み中です (NOW LOADING beside it) | loading ticker |
| `DATA04/title.psb:title_01` | logo 境界線上のホライゾン, copyright line | keep (logo D5/D9; copyright line) |
| `DATA04/gameover.psb:gameover_01` | 航行継続不能 (beside GAME OVER; halves stored upside down) | game over |
| `DATA04/keyguide.psb:keyguide` | システム, 一括鑑定, 選択, 情報切替, 追加操作, 決定, 対面切替, ソート, 戻る, メニュー消去, 詳細, 外す, 編成 | button guides |
| `DATA04/system.psb:keyguide` | 補助メニュー, 行動開始, メニュー消去, 選択, 決定, 戻る, 詳細, お店 | button guides |
| `DATA04/system.psb:system_test` | すべて, アクティブスキル, パッシブスキル, リーダー変更, パーティ解散, 会議場 機関部 輸送区 and other place tags, 決定, 技能, 任務, job names, お任せ, セット, スキル, 全解除, 難度, 内容, 未完, 種類, 受諾, 場所, 戦闘 交渉 採取, 戦 交 採 泉 扉 罠 宝, 空, 続, 了 | menus |
| `DATA04/maincmd.pak.d/maincmd.psb:UI_status` | 攻撃力, 防御力, 消費MP, 回数制限, フェイズ, 効果時間, 攻撃回数, ページ, 系, 用途, 対象, 射程, 発動, 種別, 回復, 枠 | status |
| `DATA04/maincmd.pak.d/maincmd.psb:calender` | 停泊期間:残り, 航行中, 英国 三河 安芸 平戸 下関 種子島 讃岐 堺, 月, 日 | calendar |
| `DATA04/maincmd.pak.d/maincmd.psb:option_menu` | バストアップ表示, メッセージスキップ, 全体パート, キャラ別VOICE, メッセージ速度, 初期設定に戻す, ADVパート, 戦闘パート, エフェクト表示 (SOUND-, BGM, VOICE, SE are Latin) | options |
| `DATA04/councilmap.pak.d/map.psb:map_part01` | 種子島, 三河, 安芸, 堺, 下関, 英国, 平戸, 讃岐 | world map |
| `DATA04/signframe.psb:signframe` | 是, 非 | confirmation dialogs |
| `DATA04/menuicon.pak.d/ICset.gim` | 学 遊 白 黒 巫 錬 騎 格 侍 忍 工, 戦 交 採 複, 汎用 メイン サブ ダン 究ダ ボス 名 順, 男 女, 究ボ 解説, 派遣中 待機中 受理 執行中 | menu icons, profile badge |
| `DATA04/parts.pak.d/ICset.gim` | same, but 究極 特究 修練 in place of ダン 究ダ ボス 究ボ 解説 | menu icons |
| `DATA04/menuicon.pak.d/tagset.gim` `DATA04/parts.pak.d/tagset.gim` | none (colour frames; the kanji are in ICset) | keep (no text) |
| `DATA04/menuicon.pak.d/fieldtag.gim` `DATA04/parts.pak.d/fieldtag.gim` | 27 place tags (会議場, 平原, 森林, ...) | battle/mission |
| `DATA04/mission.pak.d/room_01.gim` `DATA04/mission.pak.d/room_01LO.gim` | ? 戦 交 採 泉 扉 罠 宝 空 | dungeon map |
| `DATA03/battle1.gim` `DATA03/graphic.pak.d/battle1.gim` | 攻, 防 (ATK/DEF printed under them) | battle HUD |
| `DATA03/ssn_01.gim:lo` `DATA04/ssn_01.bco` | about 200 vertical skill names (艦砲射撃, 突く, 熱意, ...) | battle skill cards |
| `DATA03/spn_01.gim:lo` `DATA04/spn_01.bco` | about 200 vertical character skill and combo names | battle skill cards |
| `DATA01/external.pak.d/gin.gim` | 誾, the external character for 立花・誾 (not a JIS X 0208 kanji) | keep (unused once the name is romanised) |

### Screen banners and headers

| Texture | Japanese text | Screen / verdict |
|---|---|---|
| `DATA04/top_BN.psb:TBN_00` | none (corner ornament) | keep (no text) |
| `DATA04/top_BN.psb:TBN_01` `DATA04/top_BN.psb:TBN_02` `DATA04/top_BN.psb:TBN_03` `DATA04/top_BN.psb:TBN_04` `DATA04/top_BN.psb:TBN_05` `DATA04/top_BN.psb:TBN_06` `DATA04/top_BN.psb:TBN_07` `DATA04/top_BN.psb:TBN_08` `DATA04/top_BN.psb:TBN_09` `DATA04/top_BN.psb:TBN_10` `DATA04/top_BN.psb:TBN_11` `DATA04/top_BN.psb:TBN_12` `DATA04/top_BN.psb:TBN_13` `DATA04/top_BN.psb:TBN_14` `DATA04/top_BN.psb:TBN_15` `DATA04/top_BN.psb:TBN_16` `DATA04/top_BN.psb:TBN_17` `DATA04/top_BN.psb:TBN_18` `DATA04/top_BN.psb:TBN_19` `DATA04/top_BN.psb:TBN_20` `DATA04/top_BN.psb:TBN_21` `DATA04/top_BN.psb:TBN_22` `DATA04/top_BN.psb:TBN_23` `DATA04/top_BN.psb:TBN_24` `DATA04/top_BN.psb:TBN_25` `DATA04/top_BN.psb:TBN_26` `DATA04/top_BN.psb:TBN_27` `DATA04/top_BN.psb:TBN_28` `DATA04/top_BN.psb:TBN_29` `DATA04/top_BN.psb:TBN_30` `DATA04/top_BN.psb:TBN_31` `DATA04/top_BN.psb:TBN_32` `DATA04/top_BN.psb:TBN_33` `DATA04/top_BN.psb:TBN_34` `DATA04/top_BN.psb:TBN_35` `DATA04/top_BN.psb:TBN_36` `DATA04/top_BN.psb:TBN_37` | screen titles, one per texture (strings in `gfx/banners.tsv`) | menu headers |
| `DATA05/bg_f000.psb:BGpart` | 栄光丸 (AFTERNOON MIKAWA already English) | location header |
| `DATA05/bg_f001.psb:BGpart` | 教導院 | location header |
| `DATA05/bg_f002.psb:BGpart` | ミッション選択 | screen header |
| `DATA05/bg_f003.psb:BGpart` `DATA05/bga_00_00_00.psb:BGpart` | ミッション進行中 | screen header |
| `DATA05/bg_f004.psb:BGpart` | キャラクター詳細 | screen header |
| `DATA05/bg_f005.psb:BGpart` | 装備スキルセット | screen header |
| `DATA05/bg_f006.psb:BGpart` | リーダー室 | location header |
| `DATA05/bg_f007.psb:BGpart` | 審問艦 | location header |
| `DATA05/ev01.psb:BGpart` | 本日の活動, 本日の活動2, 3, 4 | screen header |

### Tutorial slides (screenshots with text burned in)

| Texture | Japanese text | Screen / verdict |
|---|---|---|
| `DATA05/ev01.psb:bg` | mission screen: コボルドナイトへのお仕置き, 綺麗どころと汚れ系, 洞窟, 戦, 汎 | tutorial |
| `DATA05/ev02.psb:bg` | これがスキル, 選んで決定！, skill names on the cards | tutorial |
| `DATA05/ev04.psb:bg` | battle screen: 物理防御, 射撃・弓 | tutorial |
| `DATA05/ev05.psb:bg` | ここが０になったらミッション失敗！ (and battle plates) | tutorial |
| `DATA05/ev06.psb:bg` | ここが１０になる前にカタをつけよう！ (and battle plates) | tutorial |
| `DATA05/ev03.psb:bg` | release advert: title, date, prices, publisher, developer, genre | redraw (whether the retail game shows it is unknown) |

### Event-card text

| Texture | Japanese text | Screen / verdict |
|---|---|---|
| `DATA04/eventcard.pak.d/eventcard_door.psb:event_font` | 扉発見！ | dungeon event |
| `DATA04/eventcard.pak.d/eventcard_drop.psb:event_font_01` | 宝物入手！, 宝箱発見！ | dungeon event |
| `DATA04/eventcard.pak.d/eventcard_force.psb:event_font` | 力場の障壁！ | dungeon event |
| `DATA04/eventcard_oasis.psb:event_font_02` | 泉発見！ | dungeon event |
| `DATA04/eventcard.pak.d/eventcard_switch.psb:event_font` | スイッチ発見！ | dungeon event |
| `DATA04/eventcard.pak.d/eventcard_trap.psb:event_font` | 罠の気配！ | dungeon event |
| `DATA04/eventcard.pak.d/eventcard_force.psb:card_1_神術` | 障壁 on the barrier signs (card_2 reads "Barriere" in German) | dungeon event |

## Pictures with text (DATA05 CGs and backgrounds; D10)

Found by OCR plus a contact-sheet sweep of 976 textures; the listed ones were then viewed and zoomed. Titles and
messages are redrawn, and so is every sign in scenery whose characters can be made out (a second sweep); scribble that
cannot be read stays. Gallery thumbnails of these CGs (`DATA04/thumbnail.pak.d`, 96x54) are illegible and stay.

| Texture | Text | Verdict |
|---|---|---|
| `DATA05/ev13_121.gim` | ホライゾン様 第3セイフティ解除 "魂の起動" お願い致します | redraw |
| `DATA05/ev13_142-03.gim` | several tilted sign-frame panels (セイフティ, 魂の起動, weapon status) | redraw what reads |
| `DATA05/ev14_311.gim` | 浅間神社 title, 刑 emblem, a red alert line on the screen | redraw |
| `DATA05/ev16_203_02.gim` | 稲荷SANCT chat log 武蔵内実況通神 (legible) | redraw |
| `DATA05/ev16_322.gim` | 承認 card (the other card is already mirrored アプリョウ-style lettering) | redraw |
| `DATA05/ev19_185.gim` | 治療中 on the four sides of the frame | redraw |
| `DATA05/ev23_216_01.gim` | warning banners beside the bombs, partly mirrored | redraw what reads |
| `DATA05/ev08_084.gim` | 通神中 | redraw |
| `DATA05/ev08_093.gim` | handwritten sheet, heading "…う方法" and lines below (legible; earlier survey said not) | redraw |
| `DATA05/GGU_064_a.gim` | 承認 on the yellow panel, upside down to the viewer | redraw |
| `DATA05/GGU_099_a.gim` | 音声受神中, written right to left as seen (earlier: "voice change") | redraw |
| `DATA05/GGU_104_a.gim` | オススメ!! 地脈間移動をお薦め致します!! | redraw |
| `DATA05/GGU_200_a.gim` | 通神中 on the held panels (earlier: 中継) | redraw |
| `DATA04/thumbnail.pak.d/GGU_999_a.gim` | 回想画像 / EVENT CG placeholder card | redraw |
| `DATA05/BG03_221.gim` | 一六三八年 少女ホライゾン・Aの冥福を祈って 武蔵住人一同 | redraw |
| `DATA05/GGU_053_a.gim` `DATA05/ev25_130_02.gim` | purification prayer on ribbons (祓へ給へ ...) | redraw (`ribbon()` in `tools/gfx_cgs.py`) |
| `DATA05/BG09_108.gim` | edge of a spell ring, partial glyphs | keep (decorative) |
| `DATA05/ev10_356.gim` | none readable (video frames) | keep (no text) |
| `DATA05/GGU_185_a.gim` | tilted, blurred panel | keep (illegible) |
| `DATA05/BG22_098.gim` | pencil map notes | keep (illegible) |
| `DATA05/BG19_154_BG1.gim` `DATA05/GGU_154_a.gim` `DATA05/GGU_176_a.gim` `DATA05/ev12_166.gim` | 浅間神社, 有り, 白砂代座, 滅多ボリ屋 on signs; those seen from behind stay mirrored | redraw |
| `DATA05/GGU_208_a.gim` `DATA05/GGU_210_a.gim` | title logo | keep (D9) |
| `DATA05/ev18_116_02.gim` | 英国 on a seal | redraw |
| `DATA05/BG01_113.gim` `DATA05/BG03_052_r.gim` `DATA05/BG03_054r.gim` `DATA05/BG03_099_r.gim` `DATA05/BG09_309.gim` `DATA05/GGU_036_a.gim` `DATA05/GGU_123_a.gim` `DATA05/ev09_344-01_3.gim` | street boards 多摩 / 奥多摩 / 村山, 千客萬来 banners, 酒処 lantern | redraw |
| `DATA05/BG05_309.gim` `DATA05/BG05_323.gim` `DATA05/BG05_325.gim` `DATA05/BG07_106_r.gim` `DATA05/BG07_107.gim` `DATA05/BG13_231.gim` `DATA05/BG13_246.gim` `DATA05/ev13_246.gim` `DATA05/BG01_091_351.gim` `DATA05/BG03_129.gim` | banners and shop curtains: 千客萬来, 備前堂, 呉服太物問屋, 茶 | redraw |
| `DATA05/BG00_002_1.gim` `DATA05/BG00_102_1.gim` `DATA05/BG06_229_239.gim` `DATA05/GGU_049_a.gim` `DATA05/GGU_107_a.gim` `DATA05/ev06_248_02.gim` | wall posters: 祭り, 生徒総会, 茶, 弓道, 清掃当番表 (the roster wheel's names are unreadable and stay) | redraw |
| `DATA05/BG05_120_132r.gim` `DATA05/BG07_169_174.gim` `DATA05/BG09_353.gim` `DATA05/ev09_353.gim` `DATA05/ev09_354_1.gim` `DATA05/ev09_354_2.gim` `DATA05/GGU_035_a.gim` `DATA05/GGU_145_a.gim` | 天下, 天 crest, school gate plaque, 会計 armband, 元信 banners, 武 on headbands | redraw |
| `DATA05/BG17_256.gim` `DATA05/BG17_290_317_BG0.gim` `DATA05/BG17_290_317_BG1.gim` `DATA05/BG19_050.gim` `DATA05/BG26_360.gim` `DATA05/ev03_204.gim` | stalls (焼き鳥, べ, ハッサンのカレー), バラシ屋 posters, parcel form and stickers | redraw |
| `DATA05/ev10_055.gim` `DATA05/ev12_032.gim` `DATA05/ev19_182.gim` `DATA05/ev21_092.gim` `DATA05/GGU_008_a.gim` | 浅間神社 / 稲荷SANCT on floating frames | redraw |
| `DATA05/GGU_020_a.gim` `DATA05/GGU_034_a.gim` | purification prayer round magic circles | redraw (`ring()`) |
| `DATA05/BG00_005_1.gim` `DATA05/BG00_005_2.gim` `DATA05/BG00_105_1.gim` `DATA05/BG00_105_2.gim` `DATA05/BG06_111.gim` | tiny timetable grid | keep (illegible) |
| `DATA05/ev00_003_00a_0.gim` `DATA05/ev00_003_00a_1.gim` `DATA05/ev00_003_00b_0.gim` `DATA05/ev00_003_00b_1.gim` `DATA05/ev00_003_00c_0.gim` `DATA05/ev00_003_00c_1.gim` `DATA05/ev00_003_00d_0.gim` `DATA05/ev00_003_00d_1.gim` `DATA05/ev00_003_00e_0.gim` `DATA05/ev00_003_00e_1.gim` `DATA05/ev00_003_00f_0.gim` `DATA05/ev00_003_00f_1.gim` `DATA05/ev00_003_00j_0.gim` `DATA05/ev00_003_00j_1.gim` | 3-6 px title strip on a book | keep (illegible) |
| `DATA05/BG01_275.gim` `DATA05/BG03_019_138.gim` `DATA05/BG18_315.gim` `DATA05/GGU_056_a.gim` | tiny door plaques and a far stall | keep (illegible) |
| `DATA05/ev12_149.gim` `DATA05/ev17_204.gim` `DATA05/ev24_049_02_1.gim` `DATA05/ev24_077.gim` `DATA05/ev24_187.gim` `DATA05/ev26_259_01.gim` `DATA05/ev26_426.gim` `DATA05/GGU_143_a.gim` `DATA05/GGU_161_a.gim` | blurred specks, calligraphy and screen text | keep (illegible) |
| `DATA05/GGU_131_a.gim` | huge cropped glowing glyph; no character can be identified | keep (illegible) |
| `DATA05/GGU_012_a.gim` | the ring text is already Latin; the panel is blank specks | keep (no Japanese) |

Already English, not rows: `side_bn.psb` (place, time and name banners; DATA04 and DATA05), `mission_eff_*`
(COMPLETE/FAILED/RESULT), `damage.gim`, `maincmd.psb` UI_main and ship, `skill_plt.gim`, `logo2`-`logo5`,
`DATA01/savedata_*.png` (title logo, SAVE DATA / SYSTEM DATA).
Checked and textless: DATA03 effect PSBs and `TURN.psb`, weapon PSBs and icons, `emblem.gim`, `missionBG_*`,
`gin.gim` aside `external.pak`.

## Dialogue portraits (DATA06)

Found in phase 8: the scene tour showed the seal on Tori's sign. All 1,965 middle-size bodies (`Tn`) were then rendered,
reduced to 428 different shapes and read on contact sheets, like the 851 shapes of the battle sprites (no text there).

| Texture | Text | Verdict |
|---|---|---|
| `DATA06/Tn001_20a.tem`, `DATA06/Tn001_20b.tem`, `DATA06/Tb001_20a.tem`, `DATA06/Tu001_20a.tem` | 禁 in a ring, on Tori's sign | redraw: NO |
| `DATA06/Tn037_17a.tem` | 大福帳, the merchant's account book | redraw: LEDGER |
| `DATA06/Tn005_17a.tem` | top half of a circled べ on an apron | keep (cut off by the edge of the picture) |
| `DATA06/Tn024_17a.tem` | gold scribble on a purple armband, 5 px high | keep (illegible) |
| `DATA06/Tn071_17a.tem` | ornamental lettering on a sleeve | keep (illegible) |

## Credits (DATA10.DAT)

`gfx/credits.tsv` holds all 253 roll lines and the 4 lines of the closing card; `tools/gfx_credits.py` draws them and
`tools/pmf.py` (from the magna-carta project) swaps the video stream inside the untouched container: same frames, keyframes
and frame sizes. `tools/build.py` encodes the movie itself when it is missing or stale (a few minutes, needs ffmpeg).

- Three scrolls on black: cast (right half, frames 225-2165), staff (left half, to 4290), sound to publisher (right half, to
  6195). A line at strip row y shows in frame i at `y - speed * (i - first)`; speeds 1.518125, 1.430625 and 1.84375 px a
  frame, measured by matching frames 100 apart. The card fades in and out over frames 6549-6700.
- Names: cast by their usual published names, characters by `glossary.md`. A `?` in the last column marks a staff or company
  name read from the kanji alone, because no published romanization turned up. Correct them there and rebuild. Codex
  checked the whole table against published credits and company sites on 2026-12-29 (23 corrections).
- Plays to the end in PPSSPP and returns to the title (2026-12-29): a throwaway ISO with the ending in the slot of the
  opening, `iso9660.patch(ISO, out, {'/PSP_GAME/USRDIR/DATA09.DAT': <the movie>})`, shows it from a cold boot.
