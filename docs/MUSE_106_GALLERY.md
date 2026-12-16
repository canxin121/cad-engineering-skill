# Complete 106-Task MUSE 3-Column Visual Comparison Gallery

- **With-Skill Pass@3**: **106 / 106 (100.0%)** | **Pass@1**: **88 / 106 (83.0%)**
- **Baseline Pass@3**: `65 / 106 (61.3%)` | **Pass@1**: `44 / 106 (41.5%)`
- **Paired Win/Loss (Pass@3)**: Skill-Only Wins **41** | Both Pass `65` | Base-Only Wins `0` | Both Fail `0`
- **Interactive Filterable Offline HTML Gallery**: Open `docs/gallery/index.html` (or `results/muse_full_106_latest/index.html`) directly in any browser.

| # | Task ID | Split | Mode | Parts | Baseline | With-Skill | Actual BBox (mm) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | [bookshelf](#1-bookshelf) | `dev` | `assembly` | 44/44 | FAIL (MISALIGNED_SIDE_FRAME_RAIL) | **PASS (att 1)** | `600.0 × 280.0 × 1200.0` |
| 2 | [workbench](#2-workbench) | `holdout` | `assembly` | 39/39 | FAIL (MISALIGNED_SIDE_FRAME_RAIL) | **PASS (att 3)** | `1200.0 × 600.0 × 864.0` |
| 3 | [shoe_rack](#3-shoe-rack) | `holdout` | `assembly` | 38/38 | FAIL (UNSUPPORTED_HORIZONTAL_SLAT) | **PASS (att 1)** | `600.0 × 280.0 × 500.0` |
| 4 | [plant_shelf](#4-plant-shelf) | `holdout` | `assembly` | 36/36 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 1)** | `630.0 × 310.0 × 750.0` |
| 5 | [chair_3_double_back](#5-chair-3-double-back) | `dev` | `assembly` | 28/28 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 1)** | `425.0 × 420.0 × 750.0` |
| 6 | [chair_4](#6-chair-4) | `holdout` | `assembly` | 28/28 | PASS (att 3) | **PASS (att 1)** | `495.4 × 560.0 × 1015.2` |
| 7 | [chair_3_tall](#7-chair-3-tall) | `holdout` | `assembly` | 25/25 | FAIL (MISALIGNED_MATING_HOLES) | **PASS (att 2)** | `410.0 × 404.0 × 900.0` |
| 8 | [chair_3](#8-chair-3) | `dev` | `assembly` | 24/24 | FAIL (PROTRUDING_STRETCHER_STUB) | **PASS (att 2)** | `400.0 × 400.0 × 609.0` |
| 9 | [chair_3_kids](#9-chair-3-kids) | `dev` | `assembly` | 24/24 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 2)** | `322.0 × 316.0 × 440.0` |
| 10 | [coat_rack](#10-coat-rack) | `holdout` | `assembly` | 23/23 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 1)** | `530.0 × 360.0 × 1700.0` |
| 11 | [chair_3_wide_back](#11-chair-3-wide-back) | `holdout` | `assembly` | 22/22 | FAIL (UNSUPPORTED_HORIZONTAL_SLAT) | **PASS (att 2)** | `430.0 × 420.0 × 650.0` |
| 12 | [over_the_door_hook](#12-over-the-door-hook) | `holdout` | `assembly` | 21/21 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 3)** | `142.0 × 860.0 × 300.0` |
| 13 | [chair_3_stool](#13-chair-3-stool) | `holdout` | `assembly` | 20/20 | FAIL (RIGID_BODY_INTERFERENCE) | **PASS (att 1)** | `410.0 × 400.0 × 450.0` |
| 14 | [stool_bar_square](#14-stool-bar-square) | `holdout` | `assembly` | 13/13 | PASS (att 2) | **PASS (att 1)** | `312.0 × 312.0 × 738.0` |
| 15 | [stool_hex_bar](#15-stool-hex-bar) | `holdout` | `assembly` | 13/13 | FAIL (RIGID_BODY_INTERFERENCE) | **PASS (att 1)** | `344.0 × 344.0 × 720.0` |
| 16 | [stool_wide_splayed](#16-stool-wide-splayed) | `holdout` | `assembly` | 13/13 | FAIL (HOVERING_LEG_TENON_NECK) | **PASS (att 1)** | `360.0 × 360.0 × 448.0` |
| 17 | [stool_octagon](#17-stool-octagon) | `holdout` | `assembly` | 11/11 | FAIL (INSUFFICIENT_STOOL_LEG_SPLAY) | **PASS (att 1)** | `352.0 × 352.0 × 464.0` |
| 18 | [stool_pentagon_five_leg](#18-stool-pentagon-five-leg) | `holdout` | `assembly` | 11/11 | FAIL (INSUFFICIENT_STOOL_LEG_SPLAY) | **PASS (att 2)** | `364.0 × 364.0 × 463.0` |
| 19 | [stool_tapered_legs](#19-stool-tapered-legs) | `holdout` | `assembly` | 11/11 | FAIL (RIGID_BODY_INTERFERENCE) | **PASS (att 1)** | `330.0 × 330.0 × 452.0` |
| 20 | [chair_stretcher](#20-chair-stretcher) | `holdout` | `assembly` | 10/10 | PASS (att 1) | **PASS (att 1)** | `420.0 × 400.0 × 860.0` |
| 21 | [stool_tripod_bar](#21-stool-tripod-bar) | `holdout` | `assembly` | 10/10 | FAIL (HOVERING_LEG_TENON_NECK) | **PASS (att 2)** | `312.0 × 312.0 × 778.0` |
| 22 | [chair3_stool_2](#22-chair3-stool-2) | `dev` | `assembly` | 9/9 | FAIL (HOVERING_LEG_TENON_NECK) | **PASS (att 1)** | `350.0 × 350.0 × 780.0` |
| 23 | [cnc_tv_stand_asym_media](#23-cnc-tv-stand-asym-media) | `holdout` | `assembly` | 9/9 | PASS (att 2) | **PASS (att 1)** | `1640.0 × 420.0 × 500.0` |
| 24 | [cnc_tv_stand_storage_bench](#24-cnc-tv-stand-storage-bench) | `holdout` | `assembly` | 9/9 | PASS (att 2) | **PASS (att 1)** | `1440.0 × 420.0 × 560.0` |
| 25 | [cnc_tv_stand_three_bay_console](#25-cnc-tv-stand-three-bay-console) | `holdout` | `assembly` | 9/9 | PASS (att 2) | **PASS (att 1)** | `1680.0 × 420.0 × 480.0` |
| 26 | [stool_bar_round](#26-stool-bar-round) | `holdout` | `assembly` | 9/9 | PASS (att 1) | **PASS (att 2)** | `320.0 × 320.0 × 760.0` |
| 27 | [stool_box_brace](#27-stool-box-brace) | `holdout` | `assembly` | 9/9 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 1)** | `326.0 × 326.0 × 444.0` |
| 28 | [stool_hex](#28-stool-hex) | `holdout` | `assembly` | 9/9 | FAIL (BBOX_DEVIATION) | **PASS (att 1)** | `368.0 × 368.0 × 454.0` |
| 29 | [stool_inset_legs](#29-stool-inset-legs) | `holdout` | `assembly` | 9/9 | PASS (att 1) | **PASS (att 1)** | `320.0 × 320.0 × 436.0` |
| 30 | [stool_low_round](#30-stool-low-round) | `holdout` | `assembly` | 9/9 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 2)** | `372.0 × 372.0 × 320.0` |
| 31 | [stool_oval_apron](#31-stool-oval-apron) | `holdout` | `assembly` | 9/9 | FAIL (INSUFFICIENT_STOOL_LEG_SPLAY) | **PASS (att 1)** | `380.0 × 292.0 × 450.0` |
| 32 | [stool_rect_compact](#32-stool-rect-compact) | `holdout` | `assembly` | 9/9 | PASS (att 1) | **PASS (att 1)** | `320.0 × 250.0 × 378.0` |
| 33 | [stool_splayed_round](#33-stool-splayed-round) | `holdout` | `assembly` | 9/9 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 2)** | `352.0 × 352.0 × 465.0` |
| 34 | [chair_cross](#34-chair-cross) | `holdout` | `assembly` | 8/8 | FAIL (OVERSIZED_OR_THROUGH_LEG_MORTISE) | **PASS (att 1)** | `430.0 × 410.0 × 849.9` |
| 35 | [chair_ladder](#35-chair-ladder) | `holdout` | `assembly` | 8/8 | PASS (att 1) | **PASS (att 1)** | `420.0 × 400.0 × 900.0` |
| 36 | [chair_split_back](#36-chair-split-back) | `holdout` | `assembly` | 7/7 | FAIL (UNBRACED_TOP_POST_HORNS) | **PASS (att 1)** | `420.0 × 400.0 × 850.0` |
| 37 | [cnc_table_workbench_wide](#37-cnc-table-workbench-wide) | `holdout` | `assembly` | 7/7 | PASS (att 2) | **PASS (att 1)** | `1800.0 × 760.0 × 760.0` |
| 38 | [cnc_tv_stand_compact_console](#38-cnc-tv-stand-compact-console) | `holdout` | `assembly` | 7/7 | PASS (att 1) | **PASS (att 2)** | `1180.0 × 380.0 × 460.0` |
| 39 | [cnc_tv_stand_low_two_bay](#39-cnc-tv-stand-low-two-bay) | `holdout` | `assembly` | 7/7 | PASS (att 2) | **PASS (att 1)** | `1380.0 × 400.0 × 460.0` |
| 40 | [stool_cross_brace](#40-stool-cross-brace) | `holdout` | `assembly` | 7/7 | PASS (att 2) | **PASS (att 1)** | `330.0 × 330.0 × 456.0` |
| 41 | [stool_round_tripod](#41-stool-round-tripod) | `holdout` | `assembly` | 7/7 | PASS (att 1) | **PASS (att 1)** | `344.0 × 344.0 × 454.0` |
| 42 | [stool_splayed_square](#42-stool-splayed-square) | `holdout` | `assembly` | 7/7 | FAIL (PROTRUDING_STRETCHER_STUB) | **PASS (att 1)** | `326.0 × 326.0 × 446.0` |
| 43 | [chair](#43-chair) | `dev` | `assembly` | 6/6 | PASS (att 3) | **PASS (att 1)** | `400.0 × 400.0 × 880.0` |
| 44 | [cnc_tv_stand_gallery](#44-cnc-tv-stand-gallery) | `holdout` | `assembly` | 6/6 | PASS (att 3) | **PASS (att 1)** | `1720.0 × 420.0 × 440.0` |
| 45 | [pen_holder_glue_double_caddy](#45-pen-holder-glue-double-caddy) | `holdout` | `assembly` | 6/6 | PASS (att 1) | **PASS (att 1)** | `126.0 × 78.0 × 112.0` |
| 46 | [pen_holder_tab_frame_square](#46-pen-holder-tab-frame-square) | `holdout` | `assembly` | 6/6 | PASS (att 1) | **PASS (att 2)** | `86.0 × 86.0 × 122.0` |
| 47 | [pen_holder_tab_front_scoop](#47-pen-holder-tab-front-scoop) | `holdout` | `assembly` | 6/6 | PASS (att 1) | **PASS (att 1)** | `92.0 × 82.0 × 122.0` |
| 48 | [cnc_shoe_rack_narrow_three_tier](#48-cnc-shoe-rack-narrow-three-tier) | `holdout` | `assembly` | 5/5 | PASS (att 1) | **PASS (att 1)** | `640.0 × 290.0 × 720.0` |
| 49 | [cnc_table_square_side](#49-cnc-table-square-side) | `holdout` | `assembly` | 5/5 | PASS (att 1) | **PASS (att 1)** | `620.0 × 620.0 × 560.0` |
| 50 | [cnc_table_study_shelf](#50-cnc-table-study-shelf) | `holdout` | `assembly` | 5/5 | FAIL (UNFILLED_PANEL_MORTISE_SLOT) | **PASS (att 1)** | `1360.0 × 660.0 × 742.0` |
| 51 | [cnc_table_writing_desk](#51-cnc-table-writing-desk) | `holdout` | `assembly` | 5/5 | PASS (att 1) | **PASS (att 1)** | `1280.0 × 620.0 × 742.0` |
| 52 | [cnc_tv_stand_soundbar_low](#52-cnc-tv-stand-soundbar-low) | `holdout` | `assembly` | 5/5 | FAIL (UNFILLED_PANEL_MORTISE_SLOT) | **PASS (att 2)** | `1500.0 × 360.0 × 380.0` |
| 53 | [laptop_stand_2](#53-laptop-stand-2) | `holdout` | `assembly` | 5/5 | FAIL (DISCONNECTED_ASSEMBLY) | **PASS (att 1)** | `800.0 × 800.0 × 347.0` |
| 54 | [pen_holder_glue_square_scoop](#54-pen-holder-glue-square-scoop) | `holdout` | `assembly` | 5/5 | PASS (att 1) | **PASS (att 1)** | `84.0 × 84.0 × 116.0` |
| 55 | [pen_holder_glue_window_box](#55-pen-holder-glue-window-box) | `holdout` | `assembly` | 5/5 | PASS (att 1) | **PASS (att 1)** | `92.0 × 76.0 × 118.0` |
| 56 | [stool](#56-stool) | `holdout` | `assembly` | 5/5 | PASS (att 3) | **PASS (att 1)** | `500.0 × 500.0 × 415.0` |
| 57 | [table](#57-table) | `holdout` | `assembly` | 5/5 | PASS (att 3) | **PASS (att 2)** | `1280.0 × 880.0 × 820.0` |
| 58 | [cnc_shoe_rack_compact_two_tier](#58-cnc-shoe-rack-compact-two-tier) | `holdout` | `assembly` | 4/4 | PASS (att 1) | **PASS (att 1)** | `720.0 × 300.0 × 420.0` |
| 59 | [cnc_table_dining_trestle](#59-cnc-table-dining-trestle) | `holdout` | `assembly` | 4/4 | FAIL (UNFILLED_TOP_MORTISE_GASH) | **PASS (att 1)** | `1600.0 × 820.0 × 750.0` |
| 60 | [pegboard_hex_table](#60-pegboard-hex-table) | `holdout` | `assembly` | 4/4 | FAIL (UNFILLED_TOP_MORTISE_GASH) | **PASS (att 1)** | `400.0 × 346.4 × 308.0` |
| 61 | [laptop_stand_1](#61-laptop-stand-1) | `holdout` | `assembly` | 3/3 | FAIL (COM_OUTSIDE_FOOTPRINT) | **PASS (att 1)** | `30.0 × 200.0 × 85.0` |
| 62 | [chair_2](#62-chair-2) | `dev` | `assembly` | 2/2 | FAIL (BLOATED_TOP_HEAVY_SHELL) | **PASS (att 2)** | `420.0 × 613.0 × 898.0` |
| 63 | [chair_2_rocker](#63-chair-2-rocker) | `dev` | `assembly` | 2/2 | FAIL (BLOATED_TOP_HEAVY_SHELL) | **PASS (att 1)** | `674.0 × 460.0 × 872.0` |
| 64 | [chair_2_stool](#64-chair-2-stool) | `dev` | `assembly` | 2/2 | PASS (att 3) | **PASS (att 1)** | `490.0 × 400.0 × 400.0` |
| 65 | [comb_bonded_backing_timber](#65-comb-bonded-backing-timber) | `holdout` | `assembly` | 2/2 | PASS (att 1) | **PASS (att 1)** | `213.0 × 58.0 × 4.0` |
| 66 | [comb_guard_sleeve_pla](#66-comb-guard-sleeve-pla) | `holdout` | `assembly` | 2/2 | FAIL (BBOX_DEVIATION) | **PASS (att 2)** | `180.0 × 31.0 × 8.0` |
| 67 | [comb_snap_handle_abs](#67-comb-snap-handle-abs) | `holdout` | `assembly` | 2/2 | FAIL (BBOX_DEVIATION) | **PASS (att 1)** | `205.0 × 38.0 × 6.0` |
| 68 | [pegboard_hex_stand](#68-pegboard-hex-stand) | `holdout` | `assembly` | 2/2 | PASS (att 2) | **PASS (att 1)** | `400.0 × 120.0 × 366.4` |
| 69 | [pegboard_stand](#69-pegboard-stand) | `holdout` | `assembly` | 2/2 | PASS (att 1) | **PASS (att 1)** | `400.0 × 120.0 × 520.0` |
| 70 | [business_card_holder](#70-business-card-holder) | `dev` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `104.0 × 20.0 × 25.0` |
| 71 | [comb_sheet_metal_wallet](#71-comb-sheet-metal-wallet) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `85.0 × 54.0 × 1.2` |
| 72 | [comb_wide_detangler_pla](#72-comb-wide-detangler-pla) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `119.6 × 47.0 × 4.5` |
| 73 | [fluted_pen_holder](#73-fluted-pen-holder) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `74.0 × 74.0 × 96.0` |
| 74 | [handle_comb](#74-handle-comb) | `holdout` | `single` | 1/1 | FAIL (BBOX_DEVIATION) | **PASS (att 1)** | `3.0 × 26.1 × 137.0` |
| 75 | [handless_comb](#75-handless-comb) | `holdout` | `single` | 1/1 | FAIL (BBOX_DEVIATION) | **PASS (att 1)** | `3.0 × 35.1 × 65.0` |
| 76 | [pegboard](#76-pegboard) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `600.0 × 400.0 × 5.0` |
| 77 | [pegboard_circle](#77-pegboard-circle) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `400.0 × 400.0 × 5.0` |
| 78 | [pegboard_frame](#78-pegboard-frame) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `500.0 × 500.0 × 15.0` |
| 79 | [pegboard_hex_board](#79-pegboard-hex-board) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `400.0 × 346.4 × 5.0` |
| 80 | [pegboard_slot](#80-pegboard-slot) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `600.0 × 400.0 × 5.0` |
| 81 | [pegboard_tray](#81-pegboard-tray) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `600.0 × 400.0 × 25.0` |
| 82 | [pen_holder](#82-pen-holder) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `100.0 × 100.0 × 150.0` |
| 83 | [pen_holder_print_fluted_square](#83-pen-holder-print-fluted-square) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `86.0 × 86.0 × 116.0` |
| 84 | [pen_holder_print_round_ribbed](#84-pen-holder-print-round-ribbed) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `86.0 × 86.0 × 118.0` |
| 85 | [pen_holder_print_tri_cluster](#85-pen-holder-print-tri-cluster) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `88.0 × 83.4 × 108.0` |
| 86 | [toothbrush_holder](#86-toothbrush-holder) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `200.0 × 100.0 × 77.3` |
| 87 | [vase](#87-vase) | `holdout` | `single` | 1/1 | PASS (att 2) | **PASS (att 1)** | `75.0 × 75.0 × 177.0` |
| 88 | [vase_amphora_soft](#88-vase-amphora-soft) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `80.0 × 80.0 × 234.0` |
| 89 | [vase_bell_short](#89-vase-bell-short) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `104.0 × 104.0 × 168.0` |
| 90 | [vase_bottle_round](#90-vase-bottle-round) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `88.0 × 88.0 × 248.0` |
| 91 | [vase_bowl_low](#91-vase-bowl-low) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `116.0 × 116.0 × 142.0` |
| 92 | [vase_bud_slim](#92-vase-bud-slim) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `76.0 × 76.0 × 208.0` |
| 93 | [vase_column_neck](#93-vase-column-neck) | `holdout` | `single` | 1/1 | PASS (att 2) | **PASS (att 1)** | `72.0 × 72.0 × 258.0` |
| 94 | [vase_gourd_tall](#94-vase-gourd-tall) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `84.0 × 84.0 × 236.0` |
| 95 | [vase_lantern_soft](#95-vase-lantern-soft) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `100.0 × 100.0 × 196.0` |
| 96 | [vase_teardrop](#96-vase-teardrop) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 2)** | `96.0 × 96.0 × 220.0` |
| 97 | [vase_urn_classic](#97-vase-urn-classic) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `92.0 × 92.0 × 226.0` |
| 98 | [vase_wave_blossom](#98-vase-wave-blossom) | `holdout` | `single` | 1/1 | FAIL (EXEC_TIMEOUT) | **PASS (att 1)** | `85.1 × 86.3 × 203.0` |
| 99 | [vase_wave_dune](#99-vase-wave-dune) | `holdout` | `single` | 1/1 | PASS (att 3) | **PASS (att 1)** | `99.5 × 99.5 × 188.0` |
| 100 | [vase_wave_fluted](#100-vase-wave-fluted) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `90.4 × 89.5 × 214.0` |
| 101 | [vase_wave_petal](#101-vase-wave-petal) | `holdout` | `single` | 1/1 | PASS (att 3) | **PASS (att 1)** | `92.1 × 92.0 × 214.0` |
| 102 | [vase_wave_ripple](#102-vase-wave-ripple) | `holdout` | `single` | 1/1 | PASS (att 1) | **PASS (att 1)** | `82.4 × 82.4 × 226.0` |
| 103 | [vase_wave_scallop](#103-vase-wave-scallop) | `holdout` | `single` | 1/1 | PASS (att 2) | **PASS (att 1)** | `88.5 × 89.9 × 206.0` |
| 104 | [vase_wave_shell](#104-vase-wave-shell) | `holdout` | `single` | 1/1 | PASS (att 2) | **PASS (att 1)** | `96.3 × 96.4 × 212.0` |
| 105 | [vase_wave_twist](#105-vase-wave-twist) | `holdout` | `single` | 1/1 | FAIL (EXEC_TIMEOUT) | **PASS (att 1)** | `101.0 × 101.0 × 230.0` |
| 106 | [wave_vase](#106-wave-vase) | `holdout` | `single` | 1/1 | PASS (att 3) | **PASS (att 1)** | `188.1 × 188.1 × 250.0` |

## 1. `bookshelf` (44 parts — Skill-Only Win)

![bookshelf](assets/muse_106/compare_bookshelf.png)

## 2. `workbench` (39 parts — Skill-Only Win)

![workbench](assets/muse_106/compare_workbench.png)

## 3. `shoe_rack` (38 parts — Skill-Only Win)

![shoe_rack](assets/muse_106/compare_shoe_rack.png)

## 4. `plant_shelf` (36 parts — Skill-Only Win)

![plant_shelf](assets/muse_106/compare_plant_shelf.png)

## 5. `chair_3_double_back` (28 parts — Skill-Only Win)

![chair_3_double_back](assets/muse_106/compare_chair_3_double_back.png)

## 6. `chair_4` (28 parts — Both Pass)

![chair_4](assets/muse_106/compare_chair_4.png)

## 7. `chair_3_tall` (25 parts — Skill-Only Win)

![chair_3_tall](assets/muse_106/compare_chair_3_tall.png)

## 8. `chair_3` (24 parts — Skill-Only Win)

![chair_3](assets/muse_106/compare_chair_3.png)

## 9. `chair_3_kids` (24 parts — Skill-Only Win)

![chair_3_kids](assets/muse_106/compare_chair_3_kids.png)

## 10. `coat_rack` (23 parts — Skill-Only Win)

![coat_rack](assets/muse_106/compare_coat_rack.png)

## 11. `chair_3_wide_back` (22 parts — Skill-Only Win)

![chair_3_wide_back](assets/muse_106/compare_chair_3_wide_back.png)

## 12. `over_the_door_hook` (21 parts — Skill-Only Win)

![over_the_door_hook](assets/muse_106/compare_over_the_door_hook.png)

## 13. `chair_3_stool` (20 parts — Skill-Only Win)

![chair_3_stool](assets/muse_106/compare_chair_3_stool.png)

## 14. `stool_bar_square` (13 parts — Both Pass)

![stool_bar_square](assets/muse_106/compare_stool_bar_square.png)

## 15. `stool_hex_bar` (13 parts — Skill-Only Win)

![stool_hex_bar](assets/muse_106/compare_stool_hex_bar.png)

## 16. `stool_wide_splayed` (13 parts — Skill-Only Win)

![stool_wide_splayed](assets/muse_106/compare_stool_wide_splayed.png)

## 17. `stool_octagon` (11 parts — Skill-Only Win)

![stool_octagon](assets/muse_106/compare_stool_octagon.png)

## 18. `stool_pentagon_five_leg` (11 parts — Skill-Only Win)

![stool_pentagon_five_leg](assets/muse_106/compare_stool_pentagon_five_leg.png)

## 19. `stool_tapered_legs` (11 parts — Skill-Only Win)

![stool_tapered_legs](assets/muse_106/compare_stool_tapered_legs.png)

## 20. `chair_stretcher` (10 parts — Both Pass)

![chair_stretcher](assets/muse_106/compare_chair_stretcher.png)

## 21. `stool_tripod_bar` (10 parts — Skill-Only Win)

![stool_tripod_bar](assets/muse_106/compare_stool_tripod_bar.png)

## 22. `chair3_stool_2` (9 parts — Skill-Only Win)

![chair3_stool_2](assets/muse_106/compare_chair3_stool_2.png)

## 23. `cnc_tv_stand_asym_media` (9 parts — Both Pass)

![cnc_tv_stand_asym_media](assets/muse_106/compare_cnc_tv_stand_asym_media.png)

## 24. `cnc_tv_stand_storage_bench` (9 parts — Both Pass)

![cnc_tv_stand_storage_bench](assets/muse_106/compare_cnc_tv_stand_storage_bench.png)

## 25. `cnc_tv_stand_three_bay_console` (9 parts — Both Pass)

![cnc_tv_stand_three_bay_console](assets/muse_106/compare_cnc_tv_stand_three_bay_console.png)

## 26. `stool_bar_round` (9 parts — Both Pass)

![stool_bar_round](assets/muse_106/compare_stool_bar_round.png)

## 27. `stool_box_brace` (9 parts — Skill-Only Win)

![stool_box_brace](assets/muse_106/compare_stool_box_brace.png)

## 28. `stool_hex` (9 parts — Skill-Only Win)

![stool_hex](assets/muse_106/compare_stool_hex.png)

## 29. `stool_inset_legs` (9 parts — Both Pass)

![stool_inset_legs](assets/muse_106/compare_stool_inset_legs.png)

## 30. `stool_low_round` (9 parts — Skill-Only Win)

![stool_low_round](assets/muse_106/compare_stool_low_round.png)

## 31. `stool_oval_apron` (9 parts — Skill-Only Win)

![stool_oval_apron](assets/muse_106/compare_stool_oval_apron.png)

## 32. `stool_rect_compact` (9 parts — Both Pass)

![stool_rect_compact](assets/muse_106/compare_stool_rect_compact.png)

## 33. `stool_splayed_round` (9 parts — Skill-Only Win)

![stool_splayed_round](assets/muse_106/compare_stool_splayed_round.png)

## 34. `chair_cross` (8 parts — Skill-Only Win)

![chair_cross](assets/muse_106/compare_chair_cross.png)

## 35. `chair_ladder` (8 parts — Both Pass)

![chair_ladder](assets/muse_106/compare_chair_ladder.png)

## 36. `chair_split_back` (7 parts — Skill-Only Win)

![chair_split_back](assets/muse_106/compare_chair_split_back.png)

## 37. `cnc_table_workbench_wide` (7 parts — Both Pass)

![cnc_table_workbench_wide](assets/muse_106/compare_cnc_table_workbench_wide.png)

## 38. `cnc_tv_stand_compact_console` (7 parts — Both Pass)

![cnc_tv_stand_compact_console](assets/muse_106/compare_cnc_tv_stand_compact_console.png)

## 39. `cnc_tv_stand_low_two_bay` (7 parts — Both Pass)

![cnc_tv_stand_low_two_bay](assets/muse_106/compare_cnc_tv_stand_low_two_bay.png)

## 40. `stool_cross_brace` (7 parts — Both Pass)

![stool_cross_brace](assets/muse_106/compare_stool_cross_brace.png)

## 41. `stool_round_tripod` (7 parts — Both Pass)

![stool_round_tripod](assets/muse_106/compare_stool_round_tripod.png)

## 42. `stool_splayed_square` (7 parts — Skill-Only Win)

![stool_splayed_square](assets/muse_106/compare_stool_splayed_square.png)

## 43. `chair` (6 parts — Both Pass)

![chair](assets/muse_106/compare_chair.png)

## 44. `cnc_tv_stand_gallery` (6 parts — Both Pass)

![cnc_tv_stand_gallery](assets/muse_106/compare_cnc_tv_stand_gallery.png)

## 45. `pen_holder_glue_double_caddy` (6 parts — Both Pass)

![pen_holder_glue_double_caddy](assets/muse_106/compare_pen_holder_glue_double_caddy.png)

## 46. `pen_holder_tab_frame_square` (6 parts — Both Pass)

![pen_holder_tab_frame_square](assets/muse_106/compare_pen_holder_tab_frame_square.png)

## 47. `pen_holder_tab_front_scoop` (6 parts — Both Pass)

![pen_holder_tab_front_scoop](assets/muse_106/compare_pen_holder_tab_front_scoop.png)

## 48. `cnc_shoe_rack_narrow_three_tier` (5 parts — Both Pass)

![cnc_shoe_rack_narrow_three_tier](assets/muse_106/compare_cnc_shoe_rack_narrow_three_tier.png)

## 49. `cnc_table_square_side` (5 parts — Both Pass)

![cnc_table_square_side](assets/muse_106/compare_cnc_table_square_side.png)

## 50. `cnc_table_study_shelf` (5 parts — Skill-Only Win)

![cnc_table_study_shelf](assets/muse_106/compare_cnc_table_study_shelf.png)

## 51. `cnc_table_writing_desk` (5 parts — Both Pass)

![cnc_table_writing_desk](assets/muse_106/compare_cnc_table_writing_desk.png)

## 52. `cnc_tv_stand_soundbar_low` (5 parts — Skill-Only Win)

![cnc_tv_stand_soundbar_low](assets/muse_106/compare_cnc_tv_stand_soundbar_low.png)

## 53. `laptop_stand_2` (5 parts — Skill-Only Win)

![laptop_stand_2](assets/muse_106/compare_laptop_stand_2.png)

## 54. `pen_holder_glue_square_scoop` (5 parts — Both Pass)

![pen_holder_glue_square_scoop](assets/muse_106/compare_pen_holder_glue_square_scoop.png)

## 55. `pen_holder_glue_window_box` (5 parts — Both Pass)

![pen_holder_glue_window_box](assets/muse_106/compare_pen_holder_glue_window_box.png)

## 56. `stool` (5 parts — Both Pass)

![stool](assets/muse_106/compare_stool.png)

## 57. `table` (5 parts — Both Pass)

![table](assets/muse_106/compare_table.png)

## 58. `cnc_shoe_rack_compact_two_tier` (4 parts — Both Pass)

![cnc_shoe_rack_compact_two_tier](assets/muse_106/compare_cnc_shoe_rack_compact_two_tier.png)

## 59. `cnc_table_dining_trestle` (4 parts — Skill-Only Win)

![cnc_table_dining_trestle](assets/muse_106/compare_cnc_table_dining_trestle.png)

## 60. `pegboard_hex_table` (4 parts — Skill-Only Win)

![pegboard_hex_table](assets/muse_106/compare_pegboard_hex_table.png)

## 61. `laptop_stand_1` (3 parts — Skill-Only Win)

![laptop_stand_1](assets/muse_106/compare_laptop_stand_1.png)

## 62. `chair_2` (2 parts — Skill-Only Win)

![chair_2](assets/muse_106/compare_chair_2.png)

## 63. `chair_2_rocker` (2 parts — Skill-Only Win)

![chair_2_rocker](assets/muse_106/compare_chair_2_rocker.png)

## 64. `chair_2_stool` (2 parts — Both Pass)

![chair_2_stool](assets/muse_106/compare_chair_2_stool.png)

## 65. `comb_bonded_backing_timber` (2 parts — Both Pass)

![comb_bonded_backing_timber](assets/muse_106/compare_comb_bonded_backing_timber.png)

## 66. `comb_guard_sleeve_pla` (2 parts — Skill-Only Win)

![comb_guard_sleeve_pla](assets/muse_106/compare_comb_guard_sleeve_pla.png)

## 67. `comb_snap_handle_abs` (2 parts — Skill-Only Win)

![comb_snap_handle_abs](assets/muse_106/compare_comb_snap_handle_abs.png)

## 68. `pegboard_hex_stand` (2 parts — Both Pass)

![pegboard_hex_stand](assets/muse_106/compare_pegboard_hex_stand.png)

## 69. `pegboard_stand` (2 parts — Both Pass)

![pegboard_stand](assets/muse_106/compare_pegboard_stand.png)

## 70. `business_card_holder` (1 part — Both Pass)

![business_card_holder](assets/muse_106/compare_business_card_holder.png)

## 71. `comb_sheet_metal_wallet` (1 part — Both Pass)

![comb_sheet_metal_wallet](assets/muse_106/compare_comb_sheet_metal_wallet.png)

## 72. `comb_wide_detangler_pla` (1 part — Both Pass)

![comb_wide_detangler_pla](assets/muse_106/compare_comb_wide_detangler_pla.png)

## 73. `fluted_pen_holder` (1 part — Both Pass)

![fluted_pen_holder](assets/muse_106/compare_fluted_pen_holder.png)

## 74. `handle_comb` (1 part — Skill-Only Win)

![handle_comb](assets/muse_106/compare_handle_comb.png)

## 75. `handless_comb` (1 part — Skill-Only Win)

![handless_comb](assets/muse_106/compare_handless_comb.png)

## 76. `pegboard` (1 part — Both Pass)

![pegboard](assets/muse_106/compare_pegboard.png)

## 77. `pegboard_circle` (1 part — Both Pass)

![pegboard_circle](assets/muse_106/compare_pegboard_circle.png)

## 78. `pegboard_frame` (1 part — Both Pass)

![pegboard_frame](assets/muse_106/compare_pegboard_frame.png)

## 79. `pegboard_hex_board` (1 part — Both Pass)

![pegboard_hex_board](assets/muse_106/compare_pegboard_hex_board.png)

## 80. `pegboard_slot` (1 part — Both Pass)

![pegboard_slot](assets/muse_106/compare_pegboard_slot.png)

## 81. `pegboard_tray` (1 part — Both Pass)

![pegboard_tray](assets/muse_106/compare_pegboard_tray.png)

## 82. `pen_holder` (1 part — Both Pass)

![pen_holder](assets/muse_106/compare_pen_holder.png)

## 83. `pen_holder_print_fluted_square` (1 part — Both Pass)

![pen_holder_print_fluted_square](assets/muse_106/compare_pen_holder_print_fluted_square.png)

## 84. `pen_holder_print_round_ribbed` (1 part — Both Pass)

![pen_holder_print_round_ribbed](assets/muse_106/compare_pen_holder_print_round_ribbed.png)

## 85. `pen_holder_print_tri_cluster` (1 part — Both Pass)

![pen_holder_print_tri_cluster](assets/muse_106/compare_pen_holder_print_tri_cluster.png)

## 86. `toothbrush_holder` (1 part — Both Pass)

![toothbrush_holder](assets/muse_106/compare_toothbrush_holder.png)

## 87. `vase` (1 part — Both Pass)

![vase](assets/muse_106/compare_vase.png)

## 88. `vase_amphora_soft` (1 part — Both Pass)

![vase_amphora_soft](assets/muse_106/compare_vase_amphora_soft.png)

## 89. `vase_bell_short` (1 part — Both Pass)

![vase_bell_short](assets/muse_106/compare_vase_bell_short.png)

## 90. `vase_bottle_round` (1 part — Both Pass)

![vase_bottle_round](assets/muse_106/compare_vase_bottle_round.png)

## 91. `vase_bowl_low` (1 part — Both Pass)

![vase_bowl_low](assets/muse_106/compare_vase_bowl_low.png)

## 92. `vase_bud_slim` (1 part — Both Pass)

![vase_bud_slim](assets/muse_106/compare_vase_bud_slim.png)

## 93. `vase_column_neck` (1 part — Both Pass)

![vase_column_neck](assets/muse_106/compare_vase_column_neck.png)

## 94. `vase_gourd_tall` (1 part — Both Pass)

![vase_gourd_tall](assets/muse_106/compare_vase_gourd_tall.png)

## 95. `vase_lantern_soft` (1 part — Both Pass)

![vase_lantern_soft](assets/muse_106/compare_vase_lantern_soft.png)

## 96. `vase_teardrop` (1 part — Both Pass)

![vase_teardrop](assets/muse_106/compare_vase_teardrop.png)

## 97. `vase_urn_classic` (1 part — Both Pass)

![vase_urn_classic](assets/muse_106/compare_vase_urn_classic.png)

## 98. `vase_wave_blossom` (1 part — Skill-Only Win)

![vase_wave_blossom](assets/muse_106/compare_vase_wave_blossom.png)

## 99. `vase_wave_dune` (1 part — Both Pass)

![vase_wave_dune](assets/muse_106/compare_vase_wave_dune.png)

## 100. `vase_wave_fluted` (1 part — Both Pass)

![vase_wave_fluted](assets/muse_106/compare_vase_wave_fluted.png)

## 101. `vase_wave_petal` (1 part — Both Pass)

![vase_wave_petal](assets/muse_106/compare_vase_wave_petal.png)

## 102. `vase_wave_ripple` (1 part — Both Pass)

![vase_wave_ripple](assets/muse_106/compare_vase_wave_ripple.png)

## 103. `vase_wave_scallop` (1 part — Both Pass)

![vase_wave_scallop](assets/muse_106/compare_vase_wave_scallop.png)

## 104. `vase_wave_shell` (1 part — Both Pass)

![vase_wave_shell](assets/muse_106/compare_vase_wave_shell.png)

## 105. `vase_wave_twist` (1 part — Skill-Only Win)

![vase_wave_twist](assets/muse_106/compare_vase_wave_twist.png)

## 106. `wave_vase` (1 part — Both Pass)

![wave_vase](assets/muse_106/compare_wave_vase.png)
