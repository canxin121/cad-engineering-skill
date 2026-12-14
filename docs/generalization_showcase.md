# Unseen Generalization Showcase (12 Diverse MUSE Tasks)

All 12 tasks below were **never used during skill tuning** and were evaluated in a single-shot run (`Attempt 1`) using the upgraded benchmark-agnostic `SKILL.md` + `cq_probe.py` physics checks (`HANGING_UNSUPPORTED_SOLID`, `UNSUPPORTED_HORIZONTAL_SLAT`, `BROKEN_MATING_BORE`, `SLOPED_REST_NO_RETENTION_LIP`, and 2D face-to-face contact filtering).

| Task | Category / Title | Baseline (pass@3) | With-Skill (Attempt 1, Strict Physics) |
| :--- | :--- | :---: | :---: |
| `shoe_rack` | Multi-Tier Slatted Shoe Rack (38 parts) | FAIL | **PASS** |
| `chair_ladder` | Ladder-Back Wooden Chair (8 parts) | PASS | **PASS** |
| `chair_2_rocker` | Curved Rocking Chair (2 parts) | FAIL | **PASS** |
| `laptop_stand_1` | Compact Sloped Laptop Stand (3 parts) | PASS | **PASS** |
| `coat_rack` | Standing Coat Rack with Pegs (23 parts) | FAIL | **PASS** |
| `cnc_table_dining_trestle` | CNC Trestle Dining Table (4 parts) | PASS | **PASS** |
| `cnc_tv_stand_asym_media` | Asymmetric Multi-Bay CNC TV Stand (9 parts) | PASS | **PASS** |
| `bookshelf` | Tall Multi-Tier Bookshelf (44 parts) | PASS | FAIL (`NOT_WATERTIGHT, UNSUPPORTED_HORIZONTAL_SLAT, MISALIGNED_MATING_HOLES`) |
| `workbench` | Heavy-Duty Timber Workbench (39 parts) | FAIL | FAIL (`RIGID_BODY_INTERFERENCE, MISALIGNED_MATING_HOLES`) |
| `stool_hex_bar` | Hexagonal Splayed Bar Stool (13 parts) | FAIL | FAIL (`DISCONNECTED_ASSEMBLY, RIGID_BODY_INTERFERENCE`) |
| `stool_round_tripod` | Round Tripod Splayed Stool (7 parts) | PASS | FAIL (`DISCONNECTED_ASSEMBLY, RIGID_BODY_INTERFERENCE`) |
| `over_the_door_hook` | Over-the-Door Multi-Hook Hanger (21 parts) | FAIL | FAIL (`HANGING_UNSUPPORTED_SOLID`) |

## Multi-Tier Slatted Shoe Rack (38 parts) (`shoe_rack`)

![Multi-Tier Slatted Shoe Rack (38 parts)](assets/gen/compare_shoe_rack.png)

## Ladder-Back Wooden Chair (8 parts) (`chair_ladder`)

![Ladder-Back Wooden Chair (8 parts)](assets/gen/compare_chair_ladder.png)

## Curved Rocking Chair (2 parts) (`chair_2_rocker`)

![Curved Rocking Chair (2 parts)](assets/gen/compare_chair_2_rocker.png)

## Compact Sloped Laptop Stand (3 parts) (`laptop_stand_1`)

![Compact Sloped Laptop Stand (3 parts)](assets/gen/compare_laptop_stand_1.png)

## Standing Coat Rack with Pegs (23 parts) (`coat_rack`)

![Standing Coat Rack with Pegs (23 parts)](assets/gen/compare_coat_rack.png)

## CNC Trestle Dining Table (4 parts) (`cnc_table_dining_trestle`)

![CNC Trestle Dining Table (4 parts)](assets/gen/compare_cnc_table_dining_trestle.png)

## Asymmetric Multi-Bay CNC TV Stand (9 parts) (`cnc_tv_stand_asym_media`)

![Asymmetric Multi-Bay CNC TV Stand (9 parts)](assets/gen/compare_cnc_tv_stand_asym_media.png)

## Tall Multi-Tier Bookshelf (44 parts) (`bookshelf`)

![Tall Multi-Tier Bookshelf (44 parts)](assets/gen/compare_bookshelf.png)

## Heavy-Duty Timber Workbench (39 parts) (`workbench`)

![Heavy-Duty Timber Workbench (39 parts)](assets/gen/compare_workbench.png)

## Hexagonal Splayed Bar Stool (13 parts) (`stool_hex_bar`)

![Hexagonal Splayed Bar Stool (13 parts)](assets/gen/compare_stool_hex_bar.png)

## Round Tripod Splayed Stool (7 parts) (`stool_round_tripod`)

![Round Tripod Splayed Stool (7 parts)](assets/gen/compare_stool_round_tripod.png)

## Over-the-Door Multi-Hook Hanger (21 parts) (`over_the_door_hook`)

![Over-the-Door Multi-Hook Hanger (21 parts)](assets/gen/compare_over_the_door_hook.png)
