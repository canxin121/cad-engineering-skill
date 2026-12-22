# MUSE 106-Task 3-Column Visual Comparison Gallery (`deepseek-v4.1-flash-1214`)

- **Model**: `deepseek-v4.1-flash-1214`
- **Official MUSE 3-Stage Evaluation (Judge: `gpt-6-luna`)**: Stage 1 Sandbox `91/106 → 104/106` | Stage 2 OCCT Valid `85/106 → 104/106` | **Official Final Score `77.7%` → `96.4%` (+18.7 pp)**
- **Execution Efficiency (Base → Skill)**: Wall Time `340.4s → 141.8s` (**-58.3%**) | Input Tokens `440.8k → 113.6k` (**-74.2%**) | Output Tokens `43,648 → 25,515` (**-41.5%**) | Shell Cmds `10.68 → 3.43` (**-67.8%**)
- **Interactive Offline HTML Gallery**: Open `docs/benchmarks/muse/deepseek-v4.1-flash-1214/index.html` or top-level `docs/index.html`.

| # | Task ID | Split | Parts | Stage 2 OCCT (Base → Skill) | Official Rubric (Base → Skill) | Wall Time (Base → Skill) | Input Tok (Base → Skill) | Actual BBox (mm) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | [`bookshelf`](comparisons/compare_bookshelf.png) | dev | 44 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 74s` | `588k → 71k` | `600.0 × 280.0 × 1200.0` |
| 2 | [`workbench`](comparisons/compare_workbench.png) | holdout | 39 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 455s` | `144k → 71k` | `1200.0 × 600.0 × 864.0` |
| 3 | [`shoe_rack`](comparisons/compare_shoe_rack.png) | holdout | 38 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 416s` | `182k → 111k` | `600.0 × 280.0 × 500.0` |
| 4 | [`plant_shelf`](comparisons/compare_plant_shelf.png) | holdout | 36 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `167s → 364s` | `170k → 133k` | `630.0 × 310.0 × 750.0` |
| 5 | [`chair_3_double_back`](comparisons/compare_chair_3_double_back.png) | dev | 28 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 128s` | `293k → 97k` | `425.0 × 420.0 × 750.0` |
| 6 | [`chair_4`](comparisons/compare_chair_4.png) | holdout | 28 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `426s → 80s` | `316k → 51k` | `560.0 × 493.9 × 1015.2` |
| 7 | [`chair_3_tall`](comparisons/compare_chair_3_tall.png) | holdout | 25 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 148s` | `222k → 74k` | `410.0 × 404.0 × 900.0` |
| 8 | [`chair_3`](comparisons/compare_chair_3.png) | dev | 24 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 222s` | `1773k → 75k` | `400.0 × 400.0 × 609.0` |
| 9 | [`chair_3_kids`](comparisons/compare_chair_3_kids.png) | dev | 24 | `FAIL` → **`PASS`** | `0/6` → **`5/6`** | `540s → 121s` | `277k → 74k` | `322.0 × 316.0 × 440.0` |
| 10 | [`coat_rack`](comparisons/compare_coat_rack.png) | holdout | 23 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `524s → 106s` | `302k → 75k` | `530.0 × 360.0 × 1700.0` |
| 11 | [`chair_3_wide_back`](comparisons/compare_chair_3_wide_back.png) | holdout | 22 | `PASS` → **`PASS`** | `6/6` → **`5/6`** | `195s → 232s` | `158k → 374k` | `430.0 × 420.0 × 650.0` |
| 12 | [`over_the_door_hook`](comparisons/compare_over_the_door_hook.png) | holdout | 21 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `424s → 178s` | `619k → 71k` | `142.0 × 860.0 × 300.0` |
| 13 | [`chair_3_stool`](comparisons/compare_chair_3_stool.png) | holdout | 20 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `319s → 142s` | `146k → 73k` | `410.0 × 400.0 × 450.0` |
| 14 | [`stool_bar_square`](comparisons/compare_stool_bar_square.png) | holdout | 13 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 138s` | `1479k → 73k` | `312.0 × 312.0 × 738.0` |
| 15 | [`stool_hex_bar`](comparisons/compare_stool_hex_bar.png) | holdout | 13 | `PASS` → **`PASS`** | `6/6` → **`5/6`** | `540s → 106s` | `913k → 51k` | `332.3 × 332.3 × 720.0` |
| 16 | [`stool_wide_splayed`](comparisons/compare_stool_wide_splayed.png) | holdout | 13 | `PASS` → **`PASS`** | `5/6` → **`5/6`** | `469s → 119s` | `985k → 52k` | `360.0 × 360.0 × 448.0` |
| 17 | [`stool_octagon`](comparisons/compare_stool_octagon.png) | holdout | 11 | `FAIL` → **`FAIL`** | `0/6` → **`0/6`** | `540s → 540s` | `178k → 456k` | `0.0 × 0.0 × 0.0` |
| 18 | [`stool_pentagon_five_leg`](comparisons/compare_stool_pentagon_five_leg.png) | holdout | 11 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 169s` | `86k → 94k` | `364.0 × 364.0 × 463.0` |
| 19 | [`stool_tapered_legs`](comparisons/compare_stool_tapered_legs.png) | holdout | 11 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `252s → 248s` | `223k → 54k` | `330.0 × 330.0 × 452.0` |
| 20 | [`chair_stretcher`](comparisons/compare_chair_stretcher.png) | holdout | 10 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `238s → 171s` | `618k → 53k` | `420.0 × 400.0 × 860.0` |
| 21 | [`stool_tripod_bar`](comparisons/compare_stool_tripod_bar.png) | holdout | 10 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 128s` | `1069k → 73k` | `312.0 × 312.0 × 778.0` |
| 22 | [`chair3_stool_2`](comparisons/compare_chair3_stool_2.png) | dev | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `120s → 59s` | `185k → 51k` | `350.0 × 350.0 × 780.0` |
| 23 | [`cnc_tv_stand_asym_media`](comparisons/compare_cnc_tv_stand_asym_media.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `311s → 158s` | `195k → 221k` | `1640.0 × 420.0 × 500.0` |
| 24 | [`cnc_tv_stand_storage_bench`](comparisons/compare_cnc_tv_stand_storage_bench.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `90s → 131s` | `99k → 53k` | `1440.0 × 420.0 × 560.0` |
| 25 | [`cnc_tv_stand_three_bay_console`](comparisons/compare_cnc_tv_stand_three_bay_console.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`5/6`** | `445s → 194s` | `370k → 53k` | `1680.0 × 420.0 × 480.0` |
| 26 | [`stool_bar_round`](comparisons/compare_stool_bar_round.png) | holdout | 9 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `150s → 121s` | `97k → 51k` | `320.0 × 320.0 × 760.0` |
| 27 | [`stool_box_brace`](comparisons/compare_stool_box_brace.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `539s → 52s` | `546k → 69k` | `326.0 × 326.0 × 444.0` |
| 28 | [`stool_hex`](comparisons/compare_stool_hex.png) | holdout | 9 | `FAIL` → **`FAIL`** | `0/6` → **`0/6`** | `540s → 540s` | `88k → 537k` | `0.0 × 0.0 × 0.0` |
| 29 | [`stool_inset_legs`](comparisons/compare_stool_inset_legs.png) | holdout | 9 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `291s → 77s` | `358k → 71k` | `320.0 × 320.0 × 436.0` |
| 30 | [`stool_low_round`](comparisons/compare_stool_low_round.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `424s → 131s` | `415k → 52k` | `372.0 × 372.0 × 320.0` |
| 31 | [`stool_oval_apron`](comparisons/compare_stool_oval_apron.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `143s → 68s` | `132k → 52k` | `380.0 × 292.0 × 450.0` |
| 32 | [`stool_rect_compact`](comparisons/compare_stool_rect_compact.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `273s → 168s` | `141k → 99k` | `320.0 × 250.0 × 378.0` |
| 33 | [`stool_splayed_round`](comparisons/compare_stool_splayed_round.png) | holdout | 9 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `502s → 97s` | `264k → 73k` | `352.0 × 352.0 × 465.0` |
| 34 | [`chair_cross`](comparisons/compare_chair_cross.png) | holdout | 8 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `225s → 86s` | `200k → 52k` | `430.0 × 410.0 × 850.0` |
| 35 | [`chair_ladder`](comparisons/compare_chair_ladder.png) | holdout | 8 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `487s → 61s` | `624k → 112k` | `420.0 × 400.0 × 900.0` |
| 36 | [`chair_split_back`](comparisons/compare_chair_split_back.png) | holdout | 7 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `226s → 189s` | `582k → 72k` | `420.0 × 400.0 × 850.0` |
| 37 | [`cnc_table_workbench_wide`](comparisons/compare_cnc_table_workbench_wide.png) | holdout | 7 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `237s → 99s` | `335k → 54k` | `1800.0 × 760.0 × 760.0` |
| 38 | [`cnc_tv_stand_compact_console`](comparisons/compare_cnc_tv_stand_compact_console.png) | holdout | 7 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `104s → 297s` | `102k → 71k` | `1180.0 × 380.0 × 460.0` |
| 39 | [`cnc_tv_stand_low_two_bay`](comparisons/compare_cnc_tv_stand_low_two_bay.png) | holdout | 7 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `240s → 114s` | `502k → 73k` | `1380.0 × 400.0 × 460.0` |
| 40 | [`stool_cross_brace`](comparisons/compare_stool_cross_brace.png) | holdout | 7 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `218s → 164s` | `299k → 51k` | `330.0 × 330.0 × 456.0` |
| 41 | [`stool_round_tripod`](comparisons/compare_stool_round_tripod.png) | holdout | 7 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 90s` | `357k → 71k` | `344.0 × 344.0 × 454.0` |
| 42 | [`stool_splayed_square`](comparisons/compare_stool_splayed_square.png) | holdout | 7 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 121s` | `139k → 72k` | `334.1 × 334.1 × 446.0` |
| 43 | [`chair`](comparisons/compare_chair.png) | dev | 6 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `58s → 31s` | `92k → 70k` | `400.0 × 400.0 × 880.0` |
| 44 | [`cnc_tv_stand_gallery`](comparisons/compare_cnc_tv_stand_gallery.png) | holdout | 6 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `493s → 105s` | `269k → 73k` | `1720.0 × 420.0 × 440.0` |
| 45 | [`pen_holder_glue_double_caddy`](comparisons/compare_pen_holder_glue_double_caddy.png) | holdout | 6 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `49s → 17s` | `107k → 50k` | `126.0 × 78.0 × 112.0` |
| 46 | [`pen_holder_tab_frame_square`](comparisons/compare_pen_holder_tab_frame_square.png) | holdout | 6 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 117s` | `2931k → 74k` | `86.0 × 86.0 × 122.0` |
| 47 | [`pen_holder_tab_front_scoop`](comparisons/compare_pen_holder_tab_front_scoop.png) | holdout | 6 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `420s → 60s` | `411k → 52k` | `92.0 × 82.0 × 122.0` |
| 48 | [`cnc_shoe_rack_narrow_three_tier`](comparisons/compare_cnc_shoe_rack_narrow_three_tier.png) | holdout | 5 | `PASS` → **`PASS`** | `4/6` → **`6/6`** | `190s → 58s` | `151k → 50k` | `640.0 × 290.0 × 720.0` |
| 49 | [`cnc_table_square_side`](comparisons/compare_cnc_table_square_side.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `174s → 88s` | `97k → 73k` | `620.0 × 620.0 × 560.0` |
| 50 | [`cnc_table_study_shelf`](comparisons/compare_cnc_table_study_shelf.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `468s → 120s` | `1954k → 74k` | `1360.0 × 660.0 × 742.0` |
| 51 | [`cnc_table_writing_desk`](comparisons/compare_cnc_table_writing_desk.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `418s → 91s` | `437k → 52k` | `1280.0 × 620.0 × 742.0` |
| 52 | [`cnc_tv_stand_soundbar_low`](comparisons/compare_cnc_tv_stand_soundbar_low.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `447s → 152s` | `676k → 183k` | `1500.0 × 360.0 × 380.0` |
| 53 | [`laptop_stand_2`](comparisons/compare_laptop_stand_2.png) | holdout | 5 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 97s` | `436k → 71k` | `800.0 × 800.0 × 347.0` |
| 54 | [`pen_holder_glue_square_scoop`](comparisons/compare_pen_holder_glue_square_scoop.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `77s → 19s` | `106k → 50k` | `84.0 × 84.0 × 116.0` |
| 55 | [`pen_holder_glue_window_box`](comparisons/compare_pen_holder_glue_window_box.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `25s → 36s` | `44k → 89k` | `92.0 × 76.0 × 118.0` |
| 56 | [`stool`](comparisons/compare_stool.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `123s → 155s` | `96k → 565k` | `500.0 × 500.0 × 415.0` |
| 57 | [`table`](comparisons/compare_table.png) | holdout | 5 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `24s → 53s` | `28k → 70k` | `1280.0 × 880.0 × 820.0` |
| 58 | [`cnc_shoe_rack_compact_two_tier`](comparisons/compare_cnc_shoe_rack_compact_two_tier.png) | holdout | 4 | `PASS` → **`PASS`** | `6/6` → **`5/6`** | `395s → 56s` | `545k → 50k` | `720.0 × 300.0 × 420.0` |
| 59 | [`cnc_table_dining_trestle`](comparisons/compare_cnc_table_dining_trestle.png) | holdout | 4 | `PASS` → **`PASS`** | `5/6` → **`6/6`** | `187s → 74s` | `265k → 51k` | `1600.0 × 820.0 × 750.0` |
| 60 | [`pegboard_hex_table`](comparisons/compare_pegboard_hex_table.png) | holdout | 4 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `207s → 74s` | `472k → 91k` | `400.0 × 346.4 × 308.0` |
| 61 | [`laptop_stand_1`](comparisons/compare_laptop_stand_1.png) | holdout | 3 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 129s` | `1006k → 50k` | `30.0 × 200.0 × 85.0` |
| 62 | [`chair_2`](comparisons/compare_chair_2.png) | dev | 2 | `PASS` → **`PASS`** | `4/6` → **`6/6`** | `384s → 420s` | `463k → 353k` | `420.0 × 611.6 × 898.0` |
| 63 | [`chair_2_rocker`](comparisons/compare_chair_2_rocker.png) | dev | 2 | `PASS` → **`PASS`** | `4/6` → **`6/6`** | `387s → 519s` | `421k → 587k` | `674.0 × 460.0 × 872.0` |
| 64 | [`chair_2_stool`](comparisons/compare_chair_2_stool.png) | dev | 2 | `PASS` → **`PASS`** | `4/6` → **`6/6`** | `231s → 60s` | `296k → 71k` | `490.0 × 400.0 × 400.0` |
| 65 | [`comb_bonded_backing_timber`](comparisons/compare_comb_bonded_backing_timber.png) | holdout | 2 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `180s → 113s` | `111k → 48k` | `213.0 × 58.0 × 4.0` |
| 66 | [`comb_guard_sleeve_pla`](comparisons/compare_comb_guard_sleeve_pla.png) | holdout | 2 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 122s` | `96k → 49k` | `180.0 × 31.0 × 8.0` |
| 67 | [`comb_snap_handle_abs`](comparisons/compare_comb_snap_handle_abs.png) | holdout | 2 | `PASS` → **`PASS`** | `0/6` → **`6/6`** | `540s → 414s` | `135k → 550k` | `205.0 × 38.0 × 6.0` |
| 68 | [`pegboard_hex_stand`](comparisons/compare_pegboard_hex_stand.png) | holdout | 2 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `203s → 216s` | `259k → 367k` | `400.0 × 120.0 × 366.4` |
| 69 | [`pegboard_stand`](comparisons/compare_pegboard_stand.png) | holdout | 2 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `170s → 55s` | `225k → 49k` | `400.0 × 120.0 × 520.0` |
| 70 | [`business_card_holder`](comparisons/compare_business_card_holder.png) | dev | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `309s → 190s` | `118k → 118k` | `104.0 × 20.0 × 25.0` |
| 71 | [`comb_sheet_metal_wallet`](comparisons/compare_comb_sheet_metal_wallet.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 82s` | `269k → 128k` | `85.0 × 54.0 × 1.2` |
| 72 | [`comb_wide_detangler_pla`](comparisons/compare_comb_wide_detangler_pla.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `241s → 36s` | `422k → 48k` | `119.6 × 47.0 × 4.5` |
| 73 | [`fluted_pen_holder`](comparisons/compare_fluted_pen_holder.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `491s → 54s` | `723k → 49k` | `74.0 × 74.0 × 96.0` |
| 74 | [`handle_comb`](comparisons/compare_handle_comb.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 105s` | `2211k → 132k` | `3.0 × 26.0 × 137.0` |
| 75 | [`handless_comb`](comparisons/compare_handless_comb.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`5/6`** | `540s → 157s` | `216k → 49k` | `3.0 × 35.0 × 65.0` |
| 76 | [`pegboard`](comparisons/compare_pegboard.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `84s → 24s` | `70k → 47k` | `600.0 × 400.0 × 5.0` |
| 77 | [`pegboard_circle`](comparisons/compare_pegboard_circle.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `40s → 17s` | `84k → 48k` | `400.0 × 400.0 × 5.0` |
| 78 | [`pegboard_frame`](comparisons/compare_pegboard_frame.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `47s → 45s` | `85k → 106k` | `500.0 × 500.0 × 15.0` |
| 79 | [`pegboard_hex_board`](comparisons/compare_pegboard_hex_board.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `177s → 27s` | `412k → 48k` | `400.0 × 346.4 × 5.0` |
| 80 | [`pegboard_slot`](comparisons/compare_pegboard_slot.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `211s → 46s` | `137k → 67k` | `600.0 × 400.0 × 5.0` |
| 81 | [`pegboard_tray`](comparisons/compare_pegboard_tray.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `65s → 154s` | `71k → 360k` | `600.0 × 400.0 × 25.0` |
| 82 | [`pen_holder`](comparisons/compare_pen_holder.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `28s → 16s` | `67k → 47k` | `100.0 × 100.0 × 150.0` |
| 83 | [`pen_holder_print_fluted_square`](comparisons/compare_pen_holder_print_fluted_square.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `196s → 26s` | `407k → 48k` | `86.0 × 86.0 × 116.0` |
| 84 | [`pen_holder_print_round_ribbed`](comparisons/compare_pen_holder_print_round_ribbed.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `40s → 26s` | `86k → 66k` | `86.0 × 86.0 × 118.0` |
| 85 | [`pen_holder_print_tri_cluster`](comparisons/compare_pen_holder_print_tri_cluster.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `115s → 25s` | `176k → 67k` | `88.0 × 83.4 × 108.0` |
| 86 | [`toothbrush_holder`](comparisons/compare_toothbrush_holder.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 374s` | `490k → 126k` | `200.0 × 100.0 × 80.0` |
| 87 | [`vase`](comparisons/compare_vase.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `303s → 41s` | `304k → 49k` | `75.0 × 75.0 × 177.0` |
| 88 | [`vase_amphora_soft`](comparisons/compare_vase_amphora_soft.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `203s → 117s` | `204k → 67k` | `79.6 × 79.6 × 234.0` |
| 89 | [`vase_bell_short`](comparisons/compare_vase_bell_short.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `357s → 95s` | `376k → 67k` | `104.0 × 104.0 × 168.0` |
| 90 | [`vase_bottle_round`](comparisons/compare_vase_bottle_round.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `92s → 109s` | `124k → 49k` | `88.0 × 88.0 × 248.0` |
| 91 | [`vase_bowl_low`](comparisons/compare_vase_bowl_low.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `289s → 32s` | `420k → 48k` | `116.3 × 116.3 × 142.0` |
| 92 | [`vase_bud_slim`](comparisons/compare_vase_bud_slim.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`5/6`** | `158s → 116s` | `246k → 281k` | `76.0 × 76.0 × 208.0` |
| 93 | [`vase_column_neck`](comparisons/compare_vase_column_neck.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 36s` | `614k → 67k` | `72.0 × 72.0 × 258.0` |
| 94 | [`vase_gourd_tall`](comparisons/compare_vase_gourd_tall.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `332s → 344s` | `452k → 501k` | `84.0 × 84.0 × 236.0` |
| 95 | [`vase_lantern_soft`](comparisons/compare_vase_lantern_soft.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`5/6`** | `102s → 64s` | `142k → 87k` | `100.4 × 100.4 × 196.0` |
| 96 | [`vase_teardrop`](comparisons/compare_vase_teardrop.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 48s` | `2093k → 48k` | `96.0 × 96.0 × 220.0` |
| 97 | [`vase_urn_classic`](comparisons/compare_vase_urn_classic.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `119s → 31s` | `230k → 47k` | `92.1 × 92.1 × 226.0` |
| 98 | [`vase_wave_blossom`](comparisons/compare_vase_wave_blossom.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 113s` | `289k → 91k` | `85.0 × 85.0 × 202.0` |
| 99 | [`vase_wave_dune`](comparisons/compare_vase_wave_dune.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `540s → 138s` | `967k → 50k` | `105.3 × 105.3 × 188.0` |
| 100 | [`vase_wave_fluted`](comparisons/compare_vase_wave_fluted.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 103s` | `1315k → 89k` | `90.9 × 90.9 × 214.0` |
| 101 | [`vase_wave_petal`](comparisons/compare_vase_wave_petal.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `474s → 89s` | `503k → 70k` | `88.3 × 88.3 × 214.0` |
| 102 | [`vase_wave_ripple`](comparisons/compare_vase_wave_ripple.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`4/6`** | `517s → 426s` | `241k → 232k` | `82.4 × 82.4 × 226.0` |
| 103 | [`vase_wave_scallop`](comparisons/compare_vase_wave_scallop.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 115s` | `770k → 158k` | `87.4 × 87.7 × 206.0` |
| 104 | [`vase_wave_shell`](comparisons/compare_vase_wave_shell.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 278s` | `1150k → 168k` | `94.8 × 94.8 × 212.0` |
| 105 | [`vase_wave_twist`](comparisons/compare_vase_wave_twist.png) | holdout | 1 | `FAIL` → **`PASS`** | `0/6` → **`6/6`** | `540s → 64s` | `925k → 70k` | `100.5 × 100.7 × 230.0` |
| 106 | [`wave_vase`](comparisons/compare_wave_vase.png) | holdout | 1 | `PASS` → **`PASS`** | `6/6` → **`6/6`** | `462s → 515s` | `412k → 65k` | `190.0 × 190.0 × 250.0` |

## All 106 Visual Comparisons (Official Reference | Baseline | With-Skill)

### 1. `bookshelf` (dev, 44 parts · Official Rubric: `0/6 → 6/6`)

![bookshelf](comparisons/compare_bookshelf.png)

### 2. `workbench` (holdout, 39 parts · Official Rubric: `0/6 → 6/6`)

![workbench](comparisons/compare_workbench.png)

### 3. `shoe_rack` (holdout, 38 parts · Official Rubric: `0/6 → 6/6`)

![shoe_rack](comparisons/compare_shoe_rack.png)

### 4. `plant_shelf` (holdout, 36 parts · Official Rubric: `6/6 → 6/6`)

![plant_shelf](comparisons/compare_plant_shelf.png)

### 5. `chair_3_double_back` (dev, 28 parts · Official Rubric: `6/6 → 6/6`)

![chair_3_double_back](comparisons/compare_chair_3_double_back.png)

### 6. `chair_4` (holdout, 28 parts · Official Rubric: `6/6 → 6/6`)

![chair_4](comparisons/compare_chair_4.png)

### 7. `chair_3_tall` (holdout, 25 parts · Official Rubric: `0/6 → 6/6`)

![chair_3_tall](comparisons/compare_chair_3_tall.png)

### 8. `chair_3` (dev, 24 parts · Official Rubric: `6/6 → 6/6`)

![chair_3](comparisons/compare_chair_3.png)

### 9. `chair_3_kids` (dev, 24 parts · Official Rubric: `0/6 → 5/6`)

![chair_3_kids](comparisons/compare_chair_3_kids.png)

### 10. `coat_rack` (holdout, 23 parts · Official Rubric: `6/6 → 6/6`)

![coat_rack](comparisons/compare_coat_rack.png)

### 11. `chair_3_wide_back` (holdout, 22 parts · Official Rubric: `6/6 → 5/6`)

![chair_3_wide_back](comparisons/compare_chair_3_wide_back.png)

### 12. `over_the_door_hook` (holdout, 21 parts · Official Rubric: `0/6 → 6/6`)

![over_the_door_hook](comparisons/compare_over_the_door_hook.png)

### 13. `chair_3_stool` (holdout, 20 parts · Official Rubric: `6/6 → 6/6`)

![chair_3_stool](comparisons/compare_chair_3_stool.png)

### 14. `stool_bar_square` (holdout, 13 parts · Official Rubric: `6/6 → 6/6`)

![stool_bar_square](comparisons/compare_stool_bar_square.png)

### 15. `stool_hex_bar` (holdout, 13 parts · Official Rubric: `6/6 → 5/6`)

![stool_hex_bar](comparisons/compare_stool_hex_bar.png)

### 16. `stool_wide_splayed` (holdout, 13 parts · Official Rubric: `5/6 → 5/6`)

![stool_wide_splayed](comparisons/compare_stool_wide_splayed.png)

### 17. `stool_octagon` (holdout, 11 parts · Official Rubric: `0/6 → 0/6`)

![stool_octagon](comparisons/compare_stool_octagon.png)

### 18. `stool_pentagon_five_leg` (holdout, 11 parts · Official Rubric: `0/6 → 6/6`)

![stool_pentagon_five_leg](comparisons/compare_stool_pentagon_five_leg.png)

### 19. `stool_tapered_legs` (holdout, 11 parts · Official Rubric: `6/6 → 6/6`)

![stool_tapered_legs](comparisons/compare_stool_tapered_legs.png)

### 20. `chair_stretcher` (holdout, 10 parts · Official Rubric: `6/6 → 6/6`)

![chair_stretcher](comparisons/compare_chair_stretcher.png)

### 21. `stool_tripod_bar` (holdout, 10 parts · Official Rubric: `6/6 → 6/6`)

![stool_tripod_bar](comparisons/compare_stool_tripod_bar.png)

### 22. `chair3_stool_2` (dev, 9 parts · Official Rubric: `6/6 → 6/6`)

![chair3_stool_2](comparisons/compare_chair3_stool_2.png)

### 23. `cnc_tv_stand_asym_media` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![cnc_tv_stand_asym_media](comparisons/compare_cnc_tv_stand_asym_media.png)

### 24. `cnc_tv_stand_storage_bench` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![cnc_tv_stand_storage_bench](comparisons/compare_cnc_tv_stand_storage_bench.png)

### 25. `cnc_tv_stand_three_bay_console` (holdout, 9 parts · Official Rubric: `6/6 → 5/6`)

![cnc_tv_stand_three_bay_console](comparisons/compare_cnc_tv_stand_three_bay_console.png)

### 26. `stool_bar_round` (holdout, 9 parts · Official Rubric: `0/6 → 6/6`)

![stool_bar_round](comparisons/compare_stool_bar_round.png)

### 27. `stool_box_brace` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![stool_box_brace](comparisons/compare_stool_box_brace.png)

### 28. `stool_hex` (holdout, 9 parts · Official Rubric: `0/6 → 0/6`)

![stool_hex](comparisons/compare_stool_hex.png)

### 29. `stool_inset_legs` (holdout, 9 parts · Official Rubric: `0/6 → 6/6`)

![stool_inset_legs](comparisons/compare_stool_inset_legs.png)

### 30. `stool_low_round` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![stool_low_round](comparisons/compare_stool_low_round.png)

### 31. `stool_oval_apron` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![stool_oval_apron](comparisons/compare_stool_oval_apron.png)

### 32. `stool_rect_compact` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![stool_rect_compact](comparisons/compare_stool_rect_compact.png)

### 33. `stool_splayed_round` (holdout, 9 parts · Official Rubric: `6/6 → 6/6`)

![stool_splayed_round](comparisons/compare_stool_splayed_round.png)

### 34. `chair_cross` (holdout, 8 parts · Official Rubric: `6/6 → 6/6`)

![chair_cross](comparisons/compare_chair_cross.png)

### 35. `chair_ladder` (holdout, 8 parts · Official Rubric: `6/6 → 6/6`)

![chair_ladder](comparisons/compare_chair_ladder.png)

### 36. `chair_split_back` (holdout, 7 parts · Official Rubric: `6/6 → 6/6`)

![chair_split_back](comparisons/compare_chair_split_back.png)

### 37. `cnc_table_workbench_wide` (holdout, 7 parts · Official Rubric: `6/6 → 6/6`)

![cnc_table_workbench_wide](comparisons/compare_cnc_table_workbench_wide.png)

### 38. `cnc_tv_stand_compact_console` (holdout, 7 parts · Official Rubric: `6/6 → 6/6`)

![cnc_tv_stand_compact_console](comparisons/compare_cnc_tv_stand_compact_console.png)

### 39. `cnc_tv_stand_low_two_bay` (holdout, 7 parts · Official Rubric: `6/6 → 6/6`)

![cnc_tv_stand_low_two_bay](comparisons/compare_cnc_tv_stand_low_two_bay.png)

### 40. `stool_cross_brace` (holdout, 7 parts · Official Rubric: `6/6 → 6/6`)

![stool_cross_brace](comparisons/compare_stool_cross_brace.png)

### 41. `stool_round_tripod` (holdout, 7 parts · Official Rubric: `6/6 → 6/6`)

![stool_round_tripod](comparisons/compare_stool_round_tripod.png)

### 42. `stool_splayed_square` (holdout, 7 parts · Official Rubric: `0/6 → 6/6`)

![stool_splayed_square](comparisons/compare_stool_splayed_square.png)

### 43. `chair` (dev, 6 parts · Official Rubric: `6/6 → 6/6`)

![chair](comparisons/compare_chair.png)

### 44. `cnc_tv_stand_gallery` (holdout, 6 parts · Official Rubric: `6/6 → 6/6`)

![cnc_tv_stand_gallery](comparisons/compare_cnc_tv_stand_gallery.png)

### 45. `pen_holder_glue_double_caddy` (holdout, 6 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_glue_double_caddy](comparisons/compare_pen_holder_glue_double_caddy.png)

### 46. `pen_holder_tab_frame_square` (holdout, 6 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_tab_frame_square](comparisons/compare_pen_holder_tab_frame_square.png)

### 47. `pen_holder_tab_front_scoop` (holdout, 6 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_tab_front_scoop](comparisons/compare_pen_holder_tab_front_scoop.png)

### 48. `cnc_shoe_rack_narrow_three_tier` (holdout, 5 parts · Official Rubric: `4/6 → 6/6`)

![cnc_shoe_rack_narrow_three_tier](comparisons/compare_cnc_shoe_rack_narrow_three_tier.png)

### 49. `cnc_table_square_side` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![cnc_table_square_side](comparisons/compare_cnc_table_square_side.png)

### 50. `cnc_table_study_shelf` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![cnc_table_study_shelf](comparisons/compare_cnc_table_study_shelf.png)

### 51. `cnc_table_writing_desk` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![cnc_table_writing_desk](comparisons/compare_cnc_table_writing_desk.png)

### 52. `cnc_tv_stand_soundbar_low` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![cnc_tv_stand_soundbar_low](comparisons/compare_cnc_tv_stand_soundbar_low.png)

### 53. `laptop_stand_2` (holdout, 5 parts · Official Rubric: `0/6 → 6/6`)

![laptop_stand_2](comparisons/compare_laptop_stand_2.png)

### 54. `pen_holder_glue_square_scoop` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_glue_square_scoop](comparisons/compare_pen_holder_glue_square_scoop.png)

### 55. `pen_holder_glue_window_box` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_glue_window_box](comparisons/compare_pen_holder_glue_window_box.png)

### 56. `stool` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![stool](comparisons/compare_stool.png)

### 57. `table` (holdout, 5 parts · Official Rubric: `6/6 → 6/6`)

![table](comparisons/compare_table.png)

### 58. `cnc_shoe_rack_compact_two_tier` (holdout, 4 parts · Official Rubric: `6/6 → 5/6`)

![cnc_shoe_rack_compact_two_tier](comparisons/compare_cnc_shoe_rack_compact_two_tier.png)

### 59. `cnc_table_dining_trestle` (holdout, 4 parts · Official Rubric: `5/6 → 6/6`)

![cnc_table_dining_trestle](comparisons/compare_cnc_table_dining_trestle.png)

### 60. `pegboard_hex_table` (holdout, 4 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_hex_table](comparisons/compare_pegboard_hex_table.png)

### 61. `laptop_stand_1` (holdout, 3 parts · Official Rubric: `6/6 → 6/6`)

![laptop_stand_1](comparisons/compare_laptop_stand_1.png)

### 62. `chair_2` (dev, 2 parts · Official Rubric: `4/6 → 6/6`)

![chair_2](comparisons/compare_chair_2.png)

### 63. `chair_2_rocker` (dev, 2 parts · Official Rubric: `4/6 → 6/6`)

![chair_2_rocker](comparisons/compare_chair_2_rocker.png)

### 64. `chair_2_stool` (dev, 2 parts · Official Rubric: `4/6 → 6/6`)

![chair_2_stool](comparisons/compare_chair_2_stool.png)

### 65. `comb_bonded_backing_timber` (holdout, 2 parts · Official Rubric: `6/6 → 6/6`)

![comb_bonded_backing_timber](comparisons/compare_comb_bonded_backing_timber.png)

### 66. `comb_guard_sleeve_pla` (holdout, 2 parts · Official Rubric: `6/6 → 6/6`)

![comb_guard_sleeve_pla](comparisons/compare_comb_guard_sleeve_pla.png)

### 67. `comb_snap_handle_abs` (holdout, 2 parts · Official Rubric: `0/6 → 6/6`)

![comb_snap_handle_abs](comparisons/compare_comb_snap_handle_abs.png)

### 68. `pegboard_hex_stand` (holdout, 2 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_hex_stand](comparisons/compare_pegboard_hex_stand.png)

### 69. `pegboard_stand` (holdout, 2 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_stand](comparisons/compare_pegboard_stand.png)

### 70. `business_card_holder` (dev, 1 parts · Official Rubric: `6/6 → 6/6`)

![business_card_holder](comparisons/compare_business_card_holder.png)

### 71. `comb_sheet_metal_wallet` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![comb_sheet_metal_wallet](comparisons/compare_comb_sheet_metal_wallet.png)

### 72. `comb_wide_detangler_pla` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![comb_wide_detangler_pla](comparisons/compare_comb_wide_detangler_pla.png)

### 73. `fluted_pen_holder` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![fluted_pen_holder](comparisons/compare_fluted_pen_holder.png)

### 74. `handle_comb` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![handle_comb](comparisons/compare_handle_comb.png)

### 75. `handless_comb` (holdout, 1 parts · Official Rubric: `0/6 → 5/6`)

![handless_comb](comparisons/compare_handless_comb.png)

### 76. `pegboard` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pegboard](comparisons/compare_pegboard.png)

### 77. `pegboard_circle` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_circle](comparisons/compare_pegboard_circle.png)

### 78. `pegboard_frame` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_frame](comparisons/compare_pegboard_frame.png)

### 79. `pegboard_hex_board` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_hex_board](comparisons/compare_pegboard_hex_board.png)

### 80. `pegboard_slot` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_slot](comparisons/compare_pegboard_slot.png)

### 81. `pegboard_tray` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pegboard_tray](comparisons/compare_pegboard_tray.png)

### 82. `pen_holder` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder](comparisons/compare_pen_holder.png)

### 83. `pen_holder_print_fluted_square` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_print_fluted_square](comparisons/compare_pen_holder_print_fluted_square.png)

### 84. `pen_holder_print_round_ribbed` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_print_round_ribbed](comparisons/compare_pen_holder_print_round_ribbed.png)

### 85. `pen_holder_print_tri_cluster` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![pen_holder_print_tri_cluster](comparisons/compare_pen_holder_print_tri_cluster.png)

### 86. `toothbrush_holder` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![toothbrush_holder](comparisons/compare_toothbrush_holder.png)

### 87. `vase` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase](comparisons/compare_vase.png)

### 88. `vase_amphora_soft` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_amphora_soft](comparisons/compare_vase_amphora_soft.png)

### 89. `vase_bell_short` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_bell_short](comparisons/compare_vase_bell_short.png)

### 90. `vase_bottle_round` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_bottle_round](comparisons/compare_vase_bottle_round.png)

### 91. `vase_bowl_low` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_bowl_low](comparisons/compare_vase_bowl_low.png)

### 92. `vase_bud_slim` (holdout, 1 parts · Official Rubric: `6/6 → 5/6`)

![vase_bud_slim](comparisons/compare_vase_bud_slim.png)

### 93. `vase_column_neck` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_column_neck](comparisons/compare_vase_column_neck.png)

### 94. `vase_gourd_tall` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_gourd_tall](comparisons/compare_vase_gourd_tall.png)

### 95. `vase_lantern_soft` (holdout, 1 parts · Official Rubric: `6/6 → 5/6`)

![vase_lantern_soft](comparisons/compare_vase_lantern_soft.png)

### 96. `vase_teardrop` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_teardrop](comparisons/compare_vase_teardrop.png)

### 97. `vase_urn_classic` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_urn_classic](comparisons/compare_vase_urn_classic.png)

### 98. `vase_wave_blossom` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![vase_wave_blossom](comparisons/compare_vase_wave_blossom.png)

### 99. `vase_wave_dune` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_wave_dune](comparisons/compare_vase_wave_dune.png)

### 100. `vase_wave_fluted` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![vase_wave_fluted](comparisons/compare_vase_wave_fluted.png)

### 101. `vase_wave_petal` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![vase_wave_petal](comparisons/compare_vase_wave_petal.png)

### 102. `vase_wave_ripple` (holdout, 1 parts · Official Rubric: `6/6 → 4/6`)

![vase_wave_ripple](comparisons/compare_vase_wave_ripple.png)

### 103. `vase_wave_scallop` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![vase_wave_scallop](comparisons/compare_vase_wave_scallop.png)

### 104. `vase_wave_shell` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![vase_wave_shell](comparisons/compare_vase_wave_shell.png)

### 105. `vase_wave_twist` (holdout, 1 parts · Official Rubric: `0/6 → 6/6`)

![vase_wave_twist](comparisons/compare_vase_wave_twist.png)

### 106. `wave_vase` (holdout, 1 parts · Official Rubric: `6/6 → 6/6`)

![wave_vase](comparisons/compare_wave_vase.png)

