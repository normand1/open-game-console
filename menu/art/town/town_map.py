"""Where things are in the painting of Willowbend (gen-images/villages/willowbend.png),
in its own pixels (1536 x 1024).

    WALK      where people may walk: the union of these outlines. Animals and the
              forest path's deer use their own.
    SPOTS     named places: doors, seats, where to fish, where stalls go
    FRONT     parts of the painting that stand in front of whoever is behind them:
              an outline to cut out, and the row of its foot (anyone whose feet are
              above that row and who overlaps it is drawn behind it)
    WINDOWS   the glass of each lit window at night
    LAMPS     lights that glow at night
    CHIMNEYS  where smoke comes out
    WATER     outlines of open water, for glints, ripples and ducks
"""

WALK = [
    # The square: from the mill round the well to the stalls, and past the bakery.
    [(548, 374), (640, 366), (760, 368), (930, 364), (1180, 362), (1196, 392),
     (1300, 396), (1430, 398), (1452, 410), (1536, 404), (1536, 426), (1330, 424),
     (1112, 428), (1092, 448), (1078, 520), (1070, 600), (1040, 630), (1000, 650),
     (940, 690), (900, 720), (880, 760), (860, 790), (760, 795), (720, 790),
     (726, 700), (722, 640), (700, 600), (640, 545), (590, 500), (556, 465),
     (536, 430)],
    # In front of the bakery, down to the bridge.
    [(318, 790), (380, 806), (495, 806), (545, 792), (560, 778), (720, 778), (760, 795),
     (700, 812), (560, 815), (470, 822), (430, 818), (330, 812)],
    # Over the bridge and down the path to the bottom left.
    [(470, 808), (440, 830), (380, 850), (330, 865), (260, 875), (200, 878),
     (175, 890), (170, 920), (130, 980), (100, 1024), (200, 1024), (240, 970),
     (290, 925), (340, 905), (390, 880), (435, 858), (470, 840)],
    # Up the bank to the dock.
    [(250, 790), (300, 800), (330, 790), (310, 740), (300, 690), (290, 650),
     (282, 600), (284, 572), (288, 548), (276, 528), (214, 528), (208, 552),
     (232, 580), (248, 620), (250, 680), (238, 740)],
    # The dirt path down past the fence, out at the bottom.
    [(865, 700), (950, 700), (935, 740), (905, 800), (930, 850), (1000, 880),
     (1080, 915), (1200, 960), (1280, 990), (1300, 1024), (960, 1024), (920, 980),
     (895, 920), (880, 860), (872, 800), (862, 750)],
    # The meadow inside the fence, and the grass before the stalls. It keeps well up
    # from the fence, so nobody stands where the fence would hide their feet.
    [(1000, 650), (1040, 630), (1070, 605), (1536, 606), (1536, 790), (1440, 800),
     (1360, 850), (1300, 890), (1203, 890), (1068, 845), (1000, 810), (985, 760),
     (990, 690)],
]

# Behind the stall's counter, where the grocer stands: open again after the counter is
# taken out of WALK, and reached from its left end.
WALK_AFTER = [
    [(1076, 542), (1536, 542), (1536, 568), (1076, 568)],
]

# The forest path, for the deer only.
DEER_WALK = [
    [(370, 0), (410, 0), (405, 60), (380, 120), (360, 180), (350, 240), (310, 250),
     (318, 200), (335, 140), (355, 80)],
]

SPOTS = {
    # Doors: where someone stands to go in.
    "door_mill": (835, 372),
    "door_thatch": (1075, 368),
    "door_inn": (1382, 402),
    "door_bakery": (580, 780),
    # Where people come from and go to, off the painting.
    "edge_bridge": (150, 1060),
    "edge_south": (1110, 1060),
    "edge_east": (1580, 414),
    "edge_meadow": (1580, 700),
    "edge_forest": (390, -30),
    # Fishing: where to stand or sit, which way, and where the line lands.
    "fish_dock": (266, 540),
    "fish_dock_line": (338, 566),
    "fish_pool": (545, 418),
    "fish_pool_line": (452, 430),
    "fish_bridge": (380, 862),
    "fish_bridge_line": (390, 975),
    # The well: draw water facing it, sit on its rim.
    "well_crank": (828, 585),
    "well_seat": (790, 578),
    "well_seat2": (866, 578),
    # Seats: the low wall by the thatched cottage, the bakery's step.
    "ledge": (985, 366),
    "ledge2": (1015, 366),
    # The stall in the painting: the grocer behind it, buyers before it.
    "grocer": (1222, 560),
    "grocer2": (1430, 562),
    "grocer_buy": (1222, 628),
    "grocer_buy2": (1430, 628),
    # Sweeping, by the doors.
    "sweep_inn": (1340, 405),
    "sweep_bakery": (640, 785),
    "sweep_mill": (760, 380),
    # Sacks from the mill go to the bakery.
    "sacks": (780, 376),
    # The guard's round.
    "post": (900, 600),
    # Middle of the meadow, where the fairs go.
    "meadow": (1250, 720),
    # Birds land on the square here.
    "birds": (980, 470),
    "deer_graze": (335, 236),
}

FRONT = {
    "well": {"outline": [(762, 398), (898, 398), (898, 468), (894, 520), (890, 572),
                         (870, 580), (790, 580), (770, 572), (766, 520), (762, 468)],
             "foot": 566},
    "bakery": {"outline": [(328, 606), (420, 520), (470, 478), (498, 452), (548, 448),
                           (560, 470), (600, 505), (650, 545), (700, 590), (712, 610),
                           (724, 660), (724, 700), (728, 760), (700, 770), (600, 772),
                           (440, 775), (380, 770), (345, 700)],
               "foot": 768},
    "tree": {"outline": [(588, 830), (610, 800), (660, 785), (720, 790), (780, 790),
                         (830, 800), (862, 840), (868, 900), (860, 960), (850, 1024),
                         (600, 1024), (590, 960), (580, 890)],
             "foot": 1024},
    "blossom": {"outline": [(1282, 840), (1310, 790), (1360, 768), (1430, 760),
                            (1500, 770), (1536, 770), (1536, 1024), (1290, 1024),
                            (1278, 940)],
                "foot": 1024},
    "arch": {"outline": [(288, 918), (330, 902), (380, 878), (425, 856), (440, 838),
                         (466, 840), (468, 925), (445, 962), (330, 966), (288, 966)],
             "foot": 950},
    "stalls": {"outline": [(1098, 522), (1536, 522), (1536, 612), (1098, 612)],
               "foot": 600},
}

WINDOWS = [
    (697, 130, 722, 155), (804, 125, 826, 150), (692, 212, 718, 234), (840, 202, 865, 222),
    (695, 297, 720, 325),
    (1058, 180, 1090, 212), (976, 266, 1010, 294),
    (1263, 178, 1287, 208), (1373, 200, 1399, 230), (1251, 272, 1280, 300),
    (1486, 240, 1505, 270),
    (525, 578, 545, 602), (600, 568, 620, 597), (416, 596, 440, 632), (421, 676, 454, 710),
    (611, 686, 644, 710),
]

LAMPS = [
    (1330, 306),  # the lantern by the inn's door
    (835, 318),   # the mill's open door
]

CHIMNEYS = [(822, 12), (1078, 62), (1460, 100), (526, 452)]

WATER = [
    # The pool under the willow.
    [(300, 360), (400, 340), (470, 350), (480, 400), (470, 455), (420, 470),
     (330, 470), (290, 430)],
    # Past the dock and down to the bridge.
    [(290, 500), (380, 480), (420, 520), (400, 600), (330, 640), (290, 620)],
    [(140, 560), (200, 580), (220, 660), (190, 760), (150, 860), (60, 860),
     (80, 740), (110, 640)],
    [(330, 960), (430, 950), (470, 1024), (320, 1024)],
]

# Where ducks swim round: a loop in the pool and past the dock.
DUCK_LOOP = [(330, 420), (380, 395), (440, 410), (450, 445), (400, 455), (345, 450)]
DUCK_LOOP2 = [(300, 520), (360, 510), (395, 550), (370, 600), (315, 610), (300, 570)]

# The water wheel's fall: where the water leaves the race, and where it lands.
FALL = ((508, 272), (512, 330))
