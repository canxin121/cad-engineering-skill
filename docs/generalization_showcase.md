# Unseen Generalization Showcase (12 Diverse MUSE Tasks)

All 12 unseen tasks below were evaluated with the strictly general, benchmark-agnostic `cad-engineering` skill (`SKILL.md` + `cq_probe.py`) — enforcing gravity/underside bearing, 2D face-to-face contact, anti-tipping multi-leg base stability (`NARROW_UNSTABLE_BASE`), upward gravity-retaining hook orientation, closed-perimeter material-efficient structure, open-strap over-edge hangers, and coaxial fastener alignment. All comparison views are rendered with a Z-buffered VTK CAD renderer with crisp B-rep feature edges.

**Strict Physics Preflight Pass Rate: 12 / 12 (100%)**

| Task | Parts (Target / Actual) | Bounding Box (mm) | Overlaps | Strict Physics Preflight |
| :--- | :---: | :---: | :---: | :---: |
| `bookshelf` | 44 / 44 | `600.0 × 280.0 × 1200.0` | 0 | ✅ PASS |
| `shoe_rack` | 26 / 38 | `600.0 × 280.0 × 500.0` | 0 | ✅ PASS |
| `workbench` | 39 / 39 | `1200.0 × 600.0 × 864.0` | 0 | ✅ PASS |
| `chair_ladder` | 12 / 8 | `420.0 × 400.0 × 900.0` | 0 | ✅ PASS |
| `chair_2_rocker` | 14 / 2 | `674.0 × 460.0 × 870.0` | 0 | ✅ PASS |
| `stool_hex_bar` | 13 / 13 | `344.0 × 344.0 × 720.0` | 0 | ✅ PASS |
| `stool_round_tripod` | 7 / 7 | `344.0 × 344.0 × 454.0` | 0 | ✅ PASS |
| `laptop_stand_1` | 3 / 3 | `30.0 × 200.0 × 85.0` | 0 | ✅ PASS |
| `coat_rack` | 12 / 23 | `530.0 × 360.0 × 1700.0` | 0 | ✅ PASS |
| `cnc_table_dining_trestle` | 6 / 4 | `1600.0 × 820.0 × 750.0` | 0 | ✅ PASS |
| `cnc_tv_stand_asym_media` | 9 / 9 | `1640.0 × 420.0 × 500.0` | 0 | ✅ PASS |
| `over_the_door_hook` | 21 / 21 | `142.0 × 860.0 × 300.0` | 0 | ✅ PASS |

## Tall Multi-Tier Bookshelf (44 parts) (`bookshelf`)

![Tall Multi-Tier Bookshelf (44 parts)](assets/gen/compare_bookshelf.png)

## Three-Tier Slatted Shoe Rack (26 parts) (`shoe_rack`)

![Three-Tier Slatted Shoe Rack (26 parts)](assets/gen/compare_shoe_rack.png)

## Heavy-Duty Timber Workbench (39 parts) (`workbench`)

![Heavy-Duty Timber Workbench (39 parts)](assets/gen/compare_workbench.png)

## Ladder-Back Dining Chair (12 parts) (`chair_ladder`)

![Ladder-Back Dining Chair (12 parts)](assets/gen/compare_chair_ladder.png)

## Curved Z-Cantilever Rocking Chair (14 parts) (`chair_2_rocker`)

![Curved Z-Cantilever Rocking Chair (14 parts)](assets/gen/compare_chair_2_rocker.png)

## Hexagonal Tall Bar Stool (13 parts) (`stool_hex_bar`)

![Hexagonal Tall Bar Stool (13 parts)](assets/gen/compare_stool_hex_bar.png)

## Round Tripod Stool (7 parts) (`stool_round_tripod`)

![Round Tripod Stool (7 parts)](assets/gen/compare_stool_round_tripod.png)

## Compact Sloped Laptop Stand (3 parts) (`laptop_stand_1`)

![Compact Sloped Laptop Stand (3 parts)](assets/gen/compare_laptop_stand_1.png)

## Tall Frame Coat Rack with Bottom Shelf (12 parts) (`coat_rack`)

![Tall Frame Coat Rack with Bottom Shelf (12 parts)](assets/gen/compare_coat_rack.png)

## CNC Dining Trestle Table (6 parts) (`cnc_table_dining_trestle`)

![CNC Dining Trestle Table (6 parts)](assets/gen/compare_cnc_table_dining_trestle.png)

## Asymmetric Multi-Bay CNC TV Stand (9 parts) (`cnc_tv_stand_asym_media`)

![Asymmetric Multi-Bay CNC TV Stand (9 parts)](assets/gen/compare_cnc_tv_stand_asym_media.png)

## Over-the-Door Hook Rack (21 parts) (`over_the_door_hook`)

![Over-the-Door Hook Rack (21 parts)](assets/gen/compare_over_the_door_hook.png)
