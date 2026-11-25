"""The townsfolk: heads, hair, hats and bodies as rows of letters, and the cast made of
them. Each person is put together from parts for each way they face (d down, toward
the TV; u up, away; s side, facing right, flipped in the game for left):

    lower   the legs and boots, standing, stepping or sitting
    upper   the body and arms, ending with the belt; arms raised reach above it
    head    hair and face, with the chin on the shoulders
    hat     over the head
    held    a thing in the hands (a rod, a broom, a sack overhead)

A frame is one lower, one upper, a head and what is held, so a new pose is a new upper
or lower and every person has it. Children have the same parts with rows taken out;
stout people have two columns put in.

Letters (each person's palette gives the colours):
    R r Q   hair, its shadow and light         S s   skin and its shadow
    E       eyes                               m     a mouth, open to talk
    C c K   shirt, shadow and light            H h   hands
    L       belt                               P p   trousers
    B b     boots                              V v   beard
    X x Y Z a hat, its shadow, light and band
"""
from pixels import hexc, shade, lay, outline, flip_rows

# ---------------------------------------------------------------------- heads
# 16 wide. Row 2 is the top of the skull, row 12 the chin. Long hair runs on below.

HEADS = {
    "short": {
        "d": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRSRRSSRRSRr..",
            "..RSSSSSSSSSSr..",
            "..rSSESSSSESSr..",
            "..sSSESSSSESSs..",
            "...sSSSSSSSSs...",
            "....ssSSSSss....",
        ],
        "u": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..rRRRRRRRRRrr..",
            "..srRRRRRRRRrs..",
            "...srrrrrrrrs...",
            "....ssSSSSss....",
        ],
        "s": [
            "................",
            "................",
            ".....RRRRR......",
            "...RRRQQRRRR....",
            "..RRRQQRRRRRR...",
            "..RRQRRRRRRRRR..",
            "..RRRRRRRRRSRR..",
            "..RRRRRRRSSSSS..",
            "..rRRRRRSSSSSS..",
            "..rRRRsSSSSESS..",
            "..rrRRsSSSSESS..",
            "...rrrsSSSSSs...",
            ".....ssSSSSs....",
        ],
    },
    "spiky": {
        "d": [
            "....R..R..R.....",
            "...RR.RR.RR..R..",
            "..RRRRRRRRRRRR..",
            "..RRRQQRRRRRRR..",
            ".RRRQQRRRRRRRRr.",
            "..RRQRRRRRRRRr..",
            ".RRRRRRRRRRRRRr.",
            "..RRSRRSSRRSRr..",
            "..RSSSSSSSSSSr..",
            "..rSSESSSSESSr..",
            "..sSSESSSSESSs..",
            "...sSSSSSSSSs...",
            "....ssSSSSss....",
        ],
        "u": [
            "....R..R..R.....",
            "...RR.RR.RR..R..",
            "..RRRRRRRRRRRR..",
            "..RRRQQRRRRRRR..",
            ".RRRQQRRRRRRRRr.",
            "..RRQRRRRRRRRr..",
            ".RRRRRRRRRRRRRr.",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..rRRRRRRRRRrr..",
            "..srRRRRRRRRrs..",
            "...srrrrrrrrs...",
            "....ssSSSSss....",
        ],
        "s": [
            "...R..R.R.......",
            "..RR.RR.RR......",
            "RRRRRRRRRRR.....",
            ".RRRRQQRRRRR....",
            "RRRRQQRRRRRRR...",
            ".RRQRRRRRRRRRR..",
            "RRRRRRRRRRRSRR..",
            ".RRRRRRRRSSSSS..",
            "..rRRRRRSSSSSS..",
            "..rRRRsSSSSESS..",
            "..rrRRsSSSSESS..",
            "...rrrsSSSSSs...",
            ".....ssSSSSs....",
        ],
    },
    "bob": {
        "d": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRSSSSSSSSRr..",
            "..RrSESSSSESrr..",
            "..RrSESSSSESrr..",
            "..rrSSSSSSSSrr..",
            "...r.sSSSSs.r...",
        ],
        "u": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRrr..",
            "..rRRRRRRRRRrr..",
            "..rrrrrrrrrrrr..",
            "....ssSSSSss....",
        ],
        "s": [
            "................",
            "................",
            ".....RRRRR......",
            "...RRRQQRRRR....",
            "..RRRQQRRRRRR...",
            "..RRQRRRRRRRRR..",
            "..RRRRRRRRRRRR..",
            "..RRRRRRRRSSSS..",
            "..RRRRRRrSSSSS..",
            "..RRRRRrSSSSES..",
            "..rRRRRrSSSSES..",
            "..rrrrrrsSSSSs..",
            "...rrr.ssSSSs...",
        ],
    },
    "long": {
        "d": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            ".RRRRRSSRRRRRRr.",
            ".RRSSSSSSSSSSRr.",
            ".RrSSESSSSESSrr.",
            ".RrSSESSSSESSrr.",
            ".RrsSSSSSSSSsrr.",
            ".Rrr.ssSSSSs.rr.",
            ".Rr..........rr.",
            ".rr..........rr.",
            "..r..........r..",
        ],
        "u": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            ".RRRRRRRRRRRRRr.",
            ".RRRRRRRRRRRRRr.",
            ".RRRRRRRRRRRRrr.",
            ".RRRRRRRRRRRRrr.",
            ".RRRRRRRRRRRRrr.",
            "..RRRRRRRRRRrr..",
            "..RRRRRRRRRRrr..",
            "...rRRRRRRRrr...",
            "....rrrrrrrr....",
        ],
        "s": [
            "................",
            "................",
            ".....RRRRR......",
            "...RRRQQRRRR....",
            "..RRRQQRRRRRR...",
            "..RRQRRRRRRRRR..",
            ".RRRRRRRRRRSRR..",
            ".RRRRRRRRSSSSS..",
            ".RRRRRRRSSSSSS..",
            ".RRRRRrSSSSSES..",
            ".RRRRRrSSSSSES..",
            ".RRRRrrsSSSSs...",
            ".RRRRr.ssSSs....",
            ".RRRr...........",
            ".rRRr...........",
            "..rr............",
        ],
    },
    "bun": {
        "d": [
            ".......RR.......",
            "......RQRR......",
            "......RRRr......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRSSSSSSRRr..",
            "..RSSSSSSSSSSr..",
            "..rSSESSSSESSr..",
            "..sSSESSSSESSs..",
            "...sSSSSSSSSs...",
            "....ssSSSSss....",
        ],
        "u": [
            ".......RR.......",
            "......RQRR......",
            "......RRRr......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            "..rRRRRRRRRRrr..",
            "..srRRRRRRRRrs..",
            "...srrrrrrrrs...",
            "....ssSSSSss....",
        ],
        "s": [
            "..RR............",
            ".RQRR...........",
            ".RRRRRRRR.......",
            "..RRRQQRRRR.....",
            "..RRQQRRRRRR....",
            "..RRQRRRRRRRRR..",
            "..RRRRRRRRRSRR..",
            "..RRRRRRRSSSSS..",
            "..rRRRRRSSSSSS..",
            "..rRRRsSSSSESS..",
            "..rrRRsSSSSESS..",
            "...rrrsSSSSSs...",
            ".....ssSSSSs....",
        ],
    },
    "tails": {
        "d": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            ".RRRSRRSSRRSRrr.",
            "RRRSSSSSSSSSSrRr",
            "RrrSSESSSSESSrrr",
            "Rr.sSSESSSSESs.r",
            "rr..sSSSSSSSs..r",
            ".r...ssSSSSs....",
        ],
        "u": [
            "................",
            "................",
            "......RRRR......",
            "....RRQQRRRR....",
            "...RRQQRRRRRR...",
            "..RRQRRRRRRRRr..",
            "..RRRRRRRRRRRr..",
            ".RRRRRRRRRRRRrr.",
            "RRRRRRRRRRRRRrRr",
            "RrrRRRRRRRRRrrrr",
            "Rr.srRRRRRRrs..r",
            "rr..srrrrrrs...r",
            ".r...ssSSSSs....",
        ],
        "s": [
            "................",
            "................",
            ".....RRRRR......",
            "...RRRQQRRRR....",
            "..RRRQQRRRRRR...",
            "..RRQRRRRRRRRR..",
            ".RRRRRRRRRRSRR..",
            "RRRRRRRRRSSSSS..",
            "RRrRRRRRSSSSSS..",
            "Rr.rRRsSSSSESS..",
            "Rr.rrRsSSSSESS..",
            "r....rsSSSSSs...",
            "r....ssSSSSs....",
        ],
    },
    "bald": {
        "d": [
            "................",
            "................",
            "......SSSS......",
            "....SSKKSSSS....",
            "...SSKSSSSSSs...",
            "..SSSSSSSSSSSs..",
            "..RSSSSSSSSSSR..",
            "..RRSSSSSSSSRr..",
            "..RSSSSSSSSSSr..",
            "..rSSESSSSESSr..",
            "..sSSESSSSESSs..",
            "...sSSSSSSSSs...",
            "....ssSSSSss....",
        ],
        "u": [
            "................",
            "................",
            "......SSSS......",
            "....SSKKSSSS....",
            "...SSKSSSSSSs...",
            "..SSSSSSSSSSSs..",
            "..SSSSSSSSSSSs..",
            "..RRSSSSSSSSRr..",
            "..RRRRRRRRRRRr..",
            "..rRRRRRRRRRrr..",
            "..srrRRRRRRrrs..",
            "...srrrrrrrrs...",
            "....ssSSSSss....",
        ],
        "s": [
            "................",
            "................",
            ".....SSSSS......",
            "...SSSKKSSSS....",
            "..SSSKSSSSSSs...",
            "..SSSSSSSSSSSS..",
            "..SSSSSSSSSSSS..",
            "..RRSSSSSSSSSS..",
            "..RRRRRSSSSSSS..",
            "..rRRRsSSSSESS..",
            "..rrRRsSSSSESS..",
            "...rrrsSSSSSs...",
            ".....ssSSSSs....",
        ],
    },
    "curly": {
        "d": [
            "................",
            ".....RR.RR......",
            "...RRQRRQRRR....",
            "..RRQQRRRRQRR...",
            ".RRQRRRQRRRRRr..",
            ".RRRRRRRRRRRRRr.",
            ".rRRQRRRRQRRRrr.",
            ".RRRSRRSSRRSRRr.",
            ".rRSSSSSSSSSSRr.",
            "..rSSESSSSESSr..",
            "..sSSESSSSESSs..",
            "...sSSSSSSSSs...",
            "....ssSSSSss....",
        ],
        "u": [
            "................",
            ".....RR.RR......",
            "...RRQRRQRRR....",
            "..RRQQRRRRQRR...",
            ".RRQRRRQRRRRRr..",
            ".RRRRRRRRRRRRRr.",
            ".rRRQRRRRQRRRrr.",
            ".RRRRRRRRRRRRRr.",
            ".rRRRQRRRRQRRrr.",
            "..rRRRRRRRRRrr..",
            "..srRRRRRRRRrs..",
            "...srrrrrrrrs...",
            "....ssSSSSss....",
        ],
        "s": [
            "................",
            "....RR.RR.......",
            "..RRQRRQRRR.....",
            ".RRQQRRRRQRR....",
            "RRQRRRQRRRRRR...",
            "RRRRRRRRRRRRRR..",
            "rRRQRRRRRRSRR...",
            "RRRRRRRRSSSSSS..",
            "rRRRRRRSSSSSSS..",
            ".rRRRrsSSSSESS..",
            "..rrRRsSSSSESS..",
            "...rrrsSSSSSs...",
            ".....ssSSSSs....",
        ],
    },
}

# Beards hang from the chin: row 0 here is the head's row 9.
BEARDS = {
    "full": {
        "d": [
            "..V..........V..",
            "..VV........VV..",
            "..VVVVVVVVVVVV..",
            "...VVvVVVVvVV...",
            "...vVVVVVVVVv...",
            "....vVVVVVVv....",
            ".....vVVVVv.....",
            "......vvvv......",
        ],
        "s": [
            "................",
            "................",
            "......VVVVVVVV..",
            "......vVVVVVV...",
            "......vVVVVVV...",
            ".......vVVVVv...",
            "........vVVv....",
            "................",
        ],
    },
    "moustache": {
        "d": [
            "................",
            "................",
            "................",
            "....VVVVVVVV....",
            "....v......v....",
        ],
        "s": [
            "................",
            "................",
            "................",
            "..........VVVV..",
            "..........v.....",
        ],
    },
}

# ---------------------------------------------------------------------- hats
# Row 0 of a hat goes on the head's row `at` (negative is above the head's grid).

HATS = {
    "straw": {
        "at": 0,
        "d": [
            "......YYYY......",
            ".....YXXXXx.....",
            ".....XXXXXx.....",
            ".....ZZZZZZ.....",
            "..YYXXXXXXXXxx..",
            ".xXXYXXXXXXXXXx.",
            "..xxxxxxxxxxxx..",
        ],
        "u": [
            "......YYYY......",
            ".....YXXXXx.....",
            ".....XXXXXx.....",
            ".....ZZZZZZ.....",
            "..YYXXXXXXXXxx..",
            ".xXXYXXXXXXXXXx.",
            "..xxxxxxxxxxxx..",
        ],
        "s": [
            "......YYYY......",
            ".....YXXXXx.....",
            ".....XXXXXx.....",
            ".....ZZZZZZ.....",
            "..YYXXXXXXXXxx..",
            ".xXXXXXXXXXXXXXx",
            "..xxxxxxxxxxxx..",
        ],
    },
    "cap": {
        "at": 2,
        "d": [
            "......XXXX......",
            "....XXYYXXXX....",
            "...XYYXXXXXXx...",
            "..xXXXXXXXXXXx..",
            "..ZZZZZZZZZZZZ..",
            "...YYYYYYYYYY...",
        ],
        "u": [
            "......XXXX......",
            "....XXYYXXXX....",
            "...XYYXXXXXXx...",
            "..xXXXXXXXXXXx..",
            "..xXXXXXXXXXXx..",
            "...xxxZZZZxxx...",
        ],
        "s": [
            ".....XXXX.......",
            "...XXYYXXXX.....",
            "..XYYXXXXXXx....",
            "..xXXXXXXXXXx...",
            "..xXXXXXXXXZZZZ.",
            "...........YYYY.",
        ],
    },
    "top": {
        "at": -5,
        "d": [
            ".....XXXXXX.....",
            ".....XYXXXx.....",
            ".....XYXXXx.....",
            ".....XYXXXx.....",
            ".....XXXXXx.....",
            ".....ZZZZZZ.....",
            ".....ZZZZZZ.....",
            "...xXXXXXXXXx...",
            "....xxxxxxxx....",
        ],
        "u": [
            ".....XXXXXX.....",
            ".....XXXXYx.....",
            ".....XXXXYx.....",
            ".....XXXXYx.....",
            ".....XXXXXx.....",
            ".....ZZZZZZ.....",
            ".....ZZZZZZ.....",
            "...xXXXXXXXXx...",
            "....xxxxxxxx....",
        ],
        "s": [
            "....XXXXXX......",
            "....XYXXXx......",
            "....XYXXXx......",
            "....XYXXXx......",
            "....XXXXXx......",
            "....ZZZZZZ......",
            "....ZZZZZZ......",
            "..xXXXXXXXXXx...",
            "...xxxxxxxxx....",
        ],
    },
    "chef": {
        "at": -4,
        "d": [
            "....XYX.XXX.....",
            "...XYYXXXXXx....",
            "...XYXXXXXXx....",
            "...XXXXXXXXx....",
            "....xXXXXXx.....",
            "....XXXXXXx.....",
            "....ZZZZZZZ.....",
            "...ZZZZZZZZZ....",
        ],
        "u": [
            "....XXX.XYX.....",
            "...XXXXXXYYx....",
            "...XXXXXXXYx....",
            "...XXXXXXXXx....",
            "....xXXXXXx.....",
            "....XXXXXXx.....",
            "....ZZZZZZZ.....",
            "...ZZZZZZZZZ....",
        ],
        "s": [
            "...XYX.XXX......",
            "..XYYXXXXXx.....",
            "..XYXXXXXXx.....",
            "..XXXXXXXXx.....",
            "...xXXXXXx......",
            "...XXXXXXx......",
            "...ZZZZZZZ......",
            "..ZZZZZZZZZ.....",
        ],
    },
    "helmet": {
        "at": 1,
        "d": [
            "......YYYY......",
            "....XYYXXXXx....",
            "...XYXXXXXXXx...",
            "..XYXXXXXXXXXx..",
            "..XXXXXXXXXXXx..",
            "..ZZZZZZZZZZZZ..",
            "..x.........xx..",
            "..x..........x..",
        ],
        "u": [
            "......YYYY......",
            "....XXXXYYXx....",
            "...XXXXXXXYXx...",
            "..XXXXXXXXXYXx..",
            "..XXXXXXXXXXXx..",
            "..ZZZZZZZZZZZZ..",
            "..xXXXXXXXXXXx..",
            "..xxxxxxxxxxxx..",
        ],
        "s": [
            ".....YYYY.......",
            "...XYYXXXXx.....",
            "..XYXXXXXXXx....",
            ".XYXXXXXXXXXx...",
            ".XXXXXXXXXXXXx..",
            ".ZZZZZZZZZZZZZZ.",
            ".xXXXXX.........",
            ".xxxxx..........",
        ],
    },
    "kerchief": {
        "at": 2,
        "d": [
            "......XXXX......",
            "....XXYYXXXX....",
            "...XYYXZXXXXx...",
            "..XYXXZXXZXXXx..",
            "..XXXXXXXXXXXx..",
            "..xxxxxxxxxxxx..",
        ],
        "u": [
            "......XXXX......",
            "....XXYYXXXX....",
            "...XYYXZXXXXx...",
            "..XYXXZXXZXXXx..",
            "..XXXXXXXXXXXx..",
            "..xXXXXXXXXXXx..",
            "...xxXXXXXXxx...",
            ".....xXXXXx.....",
            "......XxXx......",
            ".....Xx..xX.....",
        ],
        "s": [
            ".....XXXX.......",
            "...XXYYXXXX.....",
            "..XYYXZXXXXX....",
            ".XYXXZXXZXXXX...",
            ".XXXXXXXXXXXXx..",
            "XXXxxxxxxxxx....",
            "XxX.............",
            ".Xx.............",
        ],
    },
    "wizard": {
        "at": -8,
        "d": [
            "..........XX....",
            ".........XXx....",
            "........XXXx....",
            ".......XYXXx....",
            "......XYXXXx....",
            "......XYXXXx....",
            ".....XYXXXXXx...",
            ".....XYXXXXXx...",
            "....XYXXXXXXXx..",
            "....ZZZZZZZZZZ..",
            "..xXXXXXXXXXXXx.",
            ".xXXXXXXXXXXXXXx",
            "..xxxxxxxxxxxxx.",
        ],
        "u": [
            "..........XX....",
            ".........XXx....",
            "........XXXx....",
            ".......XXXYx....",
            "......XXXXYx....",
            "......XXXXYx....",
            ".....XXXXXYXx...",
            ".....XXXXXYXx...",
            "....XXXXXXXYXx..",
            "....ZZZZZZZZZZ..",
            "..xXXXXXXXXXXXx.",
            ".xXXXXXXXXXXXXXx",
            "..xxxxxxxxxxxxx.",
        ],
        "s": [
            "XX..............",
            ".XXx............",
            "..XXx...........",
            "..XYXx..........",
            "...XYXXx........",
            "...XYXXx........",
            "...XYXXXXx......",
            "...XYXXXXXx.....",
            "...XYXXXXXXx....",
            "...ZZZZZZZZZ....",
            ".xXXXXXXXXXXXXx.",
            "xXXXXXXXXXXXXXXx",
            ".xxxxxxxxxxxxxx.",
        ],
    },
    "feather": {
        "at": 0,
        "d": [
            "..........ZZ....",
            ".........ZZ.....",
            "........ZZ......",
            "....XXXXZXX.....",
            "...XYYXXXXXx....",
            "..XYXXXXXXXXx...",
            "..xXXXXXXXXXXx..",
            "...xxxxxxxxxx...",
        ],
        "u": [
            "....ZZ..........",
            ".....ZZ.........",
            "......ZZ........",
            ".....XXZXXXX....",
            "....xXXXXXYYX...",
            "...xXXXXXXXXYX..",
            "..xXXXXXXXXXXx..",
            "...xxxxxxxxxx...",
        ],
        "s": [
            "ZZ..............",
            ".ZZ.............",
            "..ZZ............",
            "...ZXXXXXX......",
            "..XYYXXXXXXx....",
            ".XYXXXXXXXXXx...",
            ".xXXXXXXXXXXXXx.",
            "..xxxxxxxxxxxx..",
        ],
    },
    "jester": {
        "at": -1,
        "d": [
            ".X............Y.",
            ".XX..........YY.",
            "..XX........YY..",
            "..XXX......YYY..",
            "...XXXXXYYYYY...",
            "...XXXXXYYYYY...",
            "..XXXXXXYYYYYY..",
            "..ZZZZZZZZZZZZ..",
        ],
        "u": [
            ".Y............X.",
            ".YY..........XX.",
            "..YY........XX..",
            "..YYY......XXX..",
            "...YYYYYXXXXX...",
            "...YYYYYXXXXX...",
            "..YYYYYYXXXXXX..",
            "..ZZZZZZZZZZZZ..",
        ],
        "s": [
            "X...............",
            "XX..............",
            ".XX...Y.........",
            ".XXX..YY........",
            "..XXXXYYY.......",
            "..XXXXYYYYY.....",
            "..XXXXXYYYYYY...",
            "..ZZZZZZZZZZZZ..",
        ],
    },
    "hood": {
        "at": 1,
        "d": [
            "......XXXX......",
            "....XXYYXXXX....",
            "...XYYXXXXXXx...",
            "..XYX......XXx..",
            "..XX........Xx..",
            ".XX..........Xx.",
            ".XX..........Xx.",
            ".Xx..........xx.",
            ".Xx..........xx.",
            ".xx..........xx.",
            "..x..........x..",
        ],
        "u": [
            "......XXXX......",
            "....XXYYXXXX....",
            "...XYYXXXXXXx...",
            "..XYXXXXXXXXXx..",
            "..XXXXXXXXXXXx..",
            ".XXXXXXXXXXXXXx.",
            ".XXXXXXXXXXXXXx.",
            ".XxXXXXXXXXXXxx.",
            ".XxXXXXXXXXXXxx.",
            ".xxXXXXXXXXXXxx.",
            "..xxxxxxxxxxxx..",
        ],
        "s": [
            ".....XXXX.......",
            "...XXYYXXXX.....",
            "..XYYXXXXXXXx...",
            ".XYXXXXXX.......",
            ".XXXXXXX........",
            "XXXXXXX.........",
            "XXXXXXX.........",
            "XxXXXXx.........",
            "XxXXXxx.........",
            "xxXXxx..........",
            ".xxxx...........",
        ],
    },
    "flower": {
        "at": 4,
        "d": [
            "..........YXY...",
            "..........XZX...",
            "..........YXY...",
        ],
        "u": [
            "...YXY..........",
            "...XZX..........",
            "...YXY..........",
        ],
        "s": [
            "...YXY..........",
            "...XZX..........",
            "...YXY..........",
        ],
    },
    "bandana": {
        "at": 3,
        "d": [
            "................",
            "................",
            "..XXXXXXXXXXXX..",
            "..ZXZXZXZXZXZX..",
        ],
        "u": [
            "................",
            "................",
            "..XXXXXXXXXXXX..",
            "..ZXZXZXZXZXZX..",
            "......XxXx......",
            ".....Xx..xX.....",
        ],
        "s": [
            "................",
            "................",
            ".XXXXXXXXXXXXX..",
            "XXZXZXZXZXZXZX..",
            "Xx..............",
            ".Xx.............",
        ],
    },
}

# ---------------------------------------------------------------------- bodies
# 16 wide, the body's middle between columns 7 and 8. An upper ends with the belt row;
# `top` is how many rows of it are above the shoulders (raised arms). "1" marks the
# hand that holds a thing, "2" the other; both are drawn as hands.

UPPERS = {
    "down": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCcCc..",
            "..cCcCCCCCCccc..",
            "..cCcCCCCCCccc..",
            "..HHcCCCCCCc1H..",
            "..hhLLLLLLLLhh..",
        ],
        "u": [
            "....cCCCCCCc....",
            "...cCCCCCCCKc...",
            "..cCcCCCCCCKCc..",
            "..cCcCCCCCCcCc..",
            "..cCcCCCCCCcCc..",
            "..H1cCCCCCCcHH..",
            "..hhLLLLLLLLhh..",
        ],
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCcKCCc....",
            "....cCCcCCCc....",
            "....cCCcCCCc....",
            "....cCCH1CCc....",
            ".....LLhhLL.....",
        ],
    },
    "swing": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCcCc..",
            "..cCcCCCCCCccc..",
            "..HHcCCCCCCccc..",
            "..hhcCCCCCCcHH..",
            "....LLLLLLLLhh..",
        ],
        "u": [
            "....cCCCCCCc....",
            "...cCCCCCCCKc...",
            "..cCcCCCCCCKCc..",
            "..cCcCCCCCCcCc..",
            "..HHcCCCCCCcCc..",
            "..hhcCCCCCCcHH..",
            "....LLLLLLLLhh..",
        ],
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKcCCc....",
            "....cCCCcCCc....",
            "....cCCCCcCC....",
            "....cCCCCCHH....",
            ".....LLLLLhh....",
        ],
    },
    "swing2": {
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCcKCCCc....",
            "....ccCCCCCc....",
            "...CcCCCCCCc....",
            "...HHCCCCCCc....",
            "...hhLLLLLL.....",
        ],
    },
    # Both hands over the head, holding something up there: "1" and "2" mark them.
    "lift": {
        "top": 11,
        "d": [
            "1H............H2",
            "Hh............hH",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "cC............Cc",
            ".cC..........Cc.",
            ".cCc........cCc.",
            "..cCc......cCc..",
            "..cCcCCCCCCcCc..",
            "...cCKKCCCCCc...",
            "....cKCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
        "u": [
            "1H............H2",
            "Hh............hH",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "cC............Cc",
            ".cC..........Cc.",
            ".cCc........cCc.",
            "..cCc......cCc..",
            "..cCcCCCCCCcCc..",
            "...cCCCCCCCKc...",
            "....cCCCCCKc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
        "s": [
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            ".....LLLLLL.....",
        ],
        "over_s": [
            "............12..",
            "............HH..",
            "............Cc..",
            "............Cc..",
            "............Cc..",
            "............Cc..",
            "............Cc..",
            "............Cc..",
            "...........CCc..",
            "..........CCc...",
            ".........CCc....",
            "........cCc.....",
            "........cc......",
        ],
    },
    # One hand out, explaining.
    "talk": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCcCCHH",
            "..cCcCCCCCCccChh",
            "..cCcCCCCCCc....",
            "..HHcCCCCCCc....",
            "..hhLLLLLLLL....",
        ],
        "u": [
            "....cCCCCCCc....",
            "...cCCCCCCCKc...",
            "HHCCcCCCCCCKCc..",
            "hhCccCCCCCCcCc..",
            "....cCCCCCCcCc..",
            "....cCCCCCCcHH..",
            "....LLLLLLLLhh..",
        ],
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKcCCCCHH.",
            "....cCCCCccccHh.",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            ".....LLLLLL.....",
        ],
    },
    # A hand up by the head, and the same hand tipped out.
    "wave": {
        "top": 9,
        "d": [
            "..............HH",
            "..............Hh",
            "..............Cc",
            "..............Cc",
            "..............Cc",
            ".............CCc",
            ".............Cc.",
            "............CCc.",
            "............Cc..",
            "....cCCCCCCcCc..",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCc....",
            "..cCcCCCCCCc....",
            "..cCcCCCCCCc....",
            "..HHcCCCCCCc....",
            "..hhLLLLLLLL....",
        ],
        "u": [
            "HH..............",
            "hH..............",
            "Cc..............",
            "Cc..............",
            "Cc..............",
            "cCC.............",
            ".cC.............",
            ".cCC............",
            "..cC............",
            "..cCcCCCCCCc....",
            "...cCCCCCCCKc...",
            "....cCCCCCCKCc..",
            "....cCCCCCCcCc..",
            "....cCCCCCCcCc..",
            "....cCCCCCCcHH..",
            "....LLLLLLLLhh..",
        ],
        "s": [
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            ".....LLLLLL.....",
        ],
        "over_s": [
            ".............HH.",
            ".............Hh.",
            ".............Cc.",
            ".............Cc.",
            ".............Cc.",
            "............CCc.",
            "...........CCc..",
            "..........CCc...",
            ".........CCc....",
            "........cCc.....",
            "........cc......",
        ],
    },
    "wave2": {
        "top": 9,
        "d": [
            "...............H",
            "..............HH",
            "..............hC",
            "..............Cc",
            "..............Cc",
            ".............CCc",
            ".............Cc.",
            "............CCc.",
            "............Cc..",
            "....cCCCCCCcCc..",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCc....",
            "..cCcCCCCCCc....",
            "..cCcCCCCCCc....",
            "..HHcCCCCCCc....",
            "..hhLLLLLLLL....",
        ],
    },
    # Both arms up and out: hooray.
    "cheer": {
        "top": 9,
        "d": [
            "HH............HH",
            "hH............Hh",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "cCC..........CCc",
            ".cC..........Cc.",
            ".cCC........CCc.",
            "..cC........Cc..",
            "..cCcCCCCCCcCc..",
            "...cCKKCCCCCc...",
            "....cKCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
        "u": [
            "HH............HH",
            "hH............Hh",
            "Cc............cC",
            "Cc............cC",
            "Cc............cC",
            "cCC..........CCc",
            ".cC..........Cc.",
            ".cCC........CCc.",
            "..cC........Cc..",
            "..cCcCCCCCCcCc..",
            "...cCCCCCCCKc...",
            "....cCCCCCKc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
    },
    # Both hands together in front of the chest: a basket, a letter, a lantern.
    "hold": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCcCc..",
            "..cCCCCCCCCCCc..",
            "...ccCH12HCcc...",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
        "u": [
            "....cCCCCCCc....",
            "...cCCCCCCCKc...",
            "..cCcCCCCCCKCc..",
            "..cCCCCCCCCCCc..",
            "...ccCCCCCCcc...",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKcCCc....",
            "....cCCCCcCC....",
            "....cCCCCCcCH1..",
            "....cCCCCCCchh..",
            ".....LLLLLL.....",
        ],
    },
    # Side on, the near arm in a few places, for tools.
    "reach": {  # straight out in front, at the chest
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKcCCCCH1.",
            "....cCCCCccccHh.",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            ".....LLLLLL.....",
        ],
    },
    "low": {  # down and forward, as with a broom
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKcCCc....",
            "....cCCCCcCC....",
            "....cCCCCCcCC...",
            "....cCCCCCCcH1..",
            ".....LLLLLLhh...",
        ],
    },
    "back": {  # down and behind
        "s": [
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCcKCCCc....",
            "...cCcCCCCCc....",
            "..cCcCCCCCCc....",
            "..1HCCCCCCCc....",
            "..hh.LLLLLL.....",
        ],
    },
    "raise": {  # up behind the head, to cast or strike
        "top": 9,
        "s": [
            "..1H............",
            "..Hh............",
            "..Cc............",
            "..Cc............",
            "..cC............",
            "..cC............",
            "..cCC...........",
            "...cC...........",
            "...cCC..........",
            "....cCCCCc......",
            "....cCCKKCCc....",
            "....cCCKCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            ".....LLLLLL.....",
        ],
    },
    "aloft": {  # up and forward, past the face
        "top": 5,
        "s": [
            "................",
            "................",
            "................",
            "................",
            "................",
            ".....cCCCCc.....",
            "....cCCKKCCc....",
            "....cCCKCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            "....cCCCCCCc....",
            ".....LLLLLL.....",
        ],
        "over_s": [
            ".............1H.",
            ".............Hh.",
            "............CCc.",
            "...........CCc..",
            "..........CCc...",
            ".........CCc....",
            "........cCc.....",
            "........cc......",
        ],
    },
    # Hands at the chest, one a little higher each time: juggling, playing.
    "juggle": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCcCc..",
            "..cHHCCCCCCHHc..",
            "...hhCCCCCCcc...",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
    },
    "juggle2": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "..cCcKCCCCCcCc..",
            "..cccCCCCCCHHc..",
            "..cHHCCCCCCcc...",
            "...hhCCCCCCc....",
            "....LLLLLLLL....",
        ],
    },
    "strum": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "2HCCcKCCCCCcCc..",
            "hhCccCCCCCCccc..",
            "....cCCC1HCcc...",
            "....cCCChhCc....",
            "....LLLLLLLL....",
        ],
    },
    "strum2": {
        "d": [
            "....cCCCCCCc....",
            "...cCKKCCCCCc...",
            "2HCCcKCCCCCcCc..",
            "hhCccCCCCCCccc..",
            "....cCCCCCCcc...",
            "....cCCC1HCc....",
            "....LLLLhhLL....",
        ],
    },
    # A hand to the mouth.
    "eat": {
        "top": 2,
        "d": [
            "........1H......",
            "........Hh......",
            "....cCCCCcCc....",
            "...cCKKCCCcCc...",
            "..cCcKCCCCCcc...",
            "..cCcCCCCCCc....",
            "..cCcCCCCCCc....",
            "..HHcCCCCCCc....",
            "..hhLLLLLLLL....",
        ],
    },
    # Both hands forward on a crank or a rope, seen from behind.
    "crank": {
        "u": [
            "....cCCCCCCc....",
            "..ccCCCCCCCKcc..",
            ".cCcCCCCCCCKCCc.",
            ".cCcCCCCCCCcCc..",
            "..ccCCCCCCCcc...",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
    },
    "crank2": {
        "u": [
            "....cCCCCCCc....",
            "...cCCCCCCCKc...",
            "..cCcCCCCCCKCc..",
            "..cCcCCCCCCcCc..",
            "...ccCCCCCCcc...",
            "....cCCCCCCc....",
            "....LLLLLLLL....",
        ],
    },
}

LOWERS = {
    "stand": {
        "d": [
            ".....PPPPPP.....",
            ".....PPpPPp.....",
            ".....PPpPPp.....",
            ".....PPpPPp.....",
            "....BBBbBBBb....",
            "....bbb..bbb....",
        ],
        "s": [
            ".....PPPPPp.....",
            "......PPPp......",
            "......PPPp......",
            "......PPPp......",
            "......BBBBB.....",
            "......bbbbb.....",
        ],
    },
    "step": {
        "d": [
            ".....PPPPPP.....",
            ".....PPpPPp.....",
            ".....PPpPPp.....",
            ".....PPpBBBb....",
            "....BBBbbbb.....",
            "....bbbb........",
        ],
        "s": [
            ".....PPPPPp.....",
            ".....PPpPPp.....",
            ".....Pp..PPp....",
            "....PPp...PPp...",
            "...BBBb...BBBB..",
            "...bbb....bbbb..",
        ],
    },
    # On a seat: the knees toward the TV, or out in front.
    "sit": {
        "d": [
            ".....PPPPPP.....",
            ".....PPPPPPp....",
            ".....PPpPPpp....",
            ".....BBbBBbb....",
        ],
        "s": [
            ".....PPPPPPPPp..",
            ".....pPPPPPPPPp.",
            "............PPp.",
            "............PPp.",
            "...........BBBBb",
        ],
    },
    # On one knee, side on: to hammer a stake, pick a flower, pat a dog.
    "kneel": {
        "s": [
            ".....PPPPPp.....",
            ".....PPPPPPPp...",
            "....pPp...PPp...",
            "...BBBb...PPp...",
            "..bbbb....BBBb..",
        ],
    },
}


def lower_rows(name: str, way: str, mirror: bool = False) -> list:
    rows = LOWERS[name].get(way) or LOWERS[name]["d"]
    return flip_rows(rows) if mirror else rows


def upper_rows(name: str, way: str, mirror: bool = False) -> tuple:
    """An upper's rows, how many of them are above the shoulders, and the part of it
    drawn over the head (an arm raised in front of the face), if any."""
    part = UPPERS[name]
    rows = part.get(way) or part.get("d") or part["s"]
    over = part.get("over_" + way)
    if mirror:
        rows = flip_rows(rows)
        over = flip_rows(over) if over else None
    return rows, part.get("top", 0), over


def widen(rows: list) -> list:
    """Two more columns in the middle, for a stout person."""
    return [row[:8] + row[7] + row[8] + row[8:] for row in rows]


def shorten(rows: list, drop: set) -> list:
    return [row for i, row in enumerate(rows) if i not in drop]


def figure(person: dict, way: str, upper: str, lower: str, mirror_upper: bool = False,
           mirror_lower: bool = False, head_dy: int = 0, head_dx: int = 0, face: str = "",
           held: list | None = None, marks: dict | None = None) -> dict:
    """One frame of a person as a sprite, the middle of their feet at (0, 0).

    `held` is a list of (thing, where, at): `where` is "back" (behind the body) or
    "front" (over everything), and `at` a hand ("1", "2", or "12" for between them)
    or an (x, y) from the feet. A thing's "T" pixel, if it has one, is written into
    `marks` as "tip": where a fishing line starts or a lantern shines."""
    palette = person["palette"]
    kid = person.get("build") == "kid"
    stout = person.get("build") == "stout"
    legs = lower_rows(lower, way, mirror_lower)
    body, top, over = upper_rows(upper, way, mirror_upper)
    if kid:
        legs = shorten(legs, {1, 2}) if len(legs) >= 6 else shorten(legs, {1})
        body = shorten(body, {top + 2, top + 4})
        if over:
            over = shorten(over, {len(over) - 3})
    if stout:
        legs = widen(legs)
        body = widen(body)
        if over:
            over = widen(over)
    left = -(len(body[0]) // 2)
    sprite = {}
    hands = {}
    legs_top = -len(legs)
    body_top = legs_top - len(body)
    shoulder = body_top + top
    for grid in (body, over or []):
        for j, row in enumerate(grid):
            for i, letter in enumerate(row):
                if letter in "12":
                    hands[letter] = (left + i, body_top + j)
    if "1" in hands and "2" in hands:
        hands["12"] = ((hands["1"][0] + hands["2"][0]) // 2, min(hands["1"][1], hands["2"][1]))
    elif "1" in hands:
        hands["12"] = hands["1"]

    pal = dict(palette)
    pal["1"] = pal["2"] = pal["H"]
    held = held or []
    for thing in held:
        if thing[1] == "back":
            _hold(sprite, thing, hands, marks)
    lay(sprite, legs, pal, -(len(legs[0]) // 2), legs_top)
    lay(sprite, body, pal, left, body_top)
    if person.get("dress") and lower in ("stand", "step"):
        _dress(sprite, pal, legs_top, len(legs), person["dress"])
    if person.get("apron") and way != "u":
        _apron(sprite, pal, way, shoulder + 3, legs_top + (2 if lower in ("stand", "step") else 1), mirror_upper)
    outline(sprite)

    # The head, then a beard and a hat on it, with an outline of their own over the body.
    head_name = person.get("hair", "short")
    head = HEADS[head_name].get(way) or HEADS[head_name]["d"]
    if face == "blink":
        head = _blink(head)
    elif face == "talk":
        head = _mouth(head, way)
    elif face == "shut":
        head = _blink(_blink(head))
    head_top = shoulder - 1 - 12 + head_dy
    head_left = -8 + head_dx
    flip = mirror_upper and way == "s"
    layer = {}
    lay(layer, head, pal, head_left, head_top, flip=flip)
    beard = person.get("beard")
    if beard and way != "u":
        rows = BEARDS[beard].get(way) or BEARDS[beard]["d"]
        lay(layer, rows, pal, head_left, head_top + 9, flip=flip)
    hat = person.get("hat")
    if hat:
        rows = HATS[hat].get(way) or HATS[hat]["d"]
        lay(layer, rows, pal, head_left, head_top + HATS[hat]["at"], flip=flip)
    _stamp(sprite, layer)
    if over:
        layer = {}
        lay(layer, over, pal, left, body_top)
        _stamp(sprite, layer)
    for thing in held:
        if thing[1] == "front":
            _hold(sprite, thing, hands, marks)
    return sprite


def _stamp(sprite: dict, layer: dict) -> None:
    """Lays a part over the sprite with an outline of its own."""
    sprite.update(layer)
    outline(sprite, only=set(layer))


def _hold(sprite: dict, held: tuple, hands: dict, marks: dict | None) -> None:
    thing, _, at = held
    if isinstance(at, str):
        x, y = hands.get(at, (0, -12))
    else:
        x, y = at
    rows = thing["rows"]
    gx, gy = _find(rows, "g")
    layer = {}
    lay(layer, rows, thing["palette"], x - gx, y - gy)
    _stamp(sprite, layer)
    if marks is not None and any("T" in row for row in rows):
        tx, ty = _find(rows, "T")
        marks["tip"] = (x - gx + tx, y - gy + ty)


def _find(rows: list, letter: str) -> tuple:
    for j, row in enumerate(rows):
        i = row.find(letter)
        if i >= 0:
            return i, j
    return len(rows[0]) // 2, len(rows) - 1


def _blink(rows: list) -> list:
    out = []
    seen = set()
    for row in rows:
        new = list(row)
        for i, letter in enumerate(row):
            if letter == "E" and i not in seen:
                new[i] = "S"
                seen.add(i)
        out.append("".join(new))
    return out


def _mouth(rows: list, way: str) -> list:
    out = list(rows)
    row = list(out[11])
    if way == "d":
        row[7] = "m"
        row[8] = "m"
    elif way == "s":
        row[11] = "m"
    out[11] = "".join(row)
    return out


def _dress(sprite: dict, pal: dict, legs_top: int, rows: int, kind: str) -> None:
    """Trousers become a skirt: each row filled across, flaring a little lower down.
    A long dress or robe reaches the boots' top row too."""
    reach = rows - 1 if kind == "long" else rows - 2
    for j in range(reach):
        y = legs_top + j
        xs = [x for (x, yy) in sprite if yy == y]
        if not xs:
            continue
        flare = 1 if j >= reach // 2 else 0
        x0, x1 = min(xs) - flare, max(xs) + flare
        for x in range(x0, x1 + 1):
            dark = x == x1 or j == reach - 1
            sprite[(x, y)] = pal["p"] if dark else pal["P"]


def _apron(sprite: dict, pal: dict, way: str, y0: int, y1: int, mirrored: bool) -> None:
    """A light panel down the front (or the front edge, side on)."""
    colour = pal.get("A", (240, 236, 226, 255))
    dark = shade(colour, 0.82)
    belt = [x for (x, y) in sprite if y == y0]
    if not belt:
        return
    front = min(belt) if mirrored else max(belt)
    for y in range(y0, y1 + 1):
        if way == "d":
            xs = range(-2, 2)
        else:
            xs = range(front, front + 2) if mirrored else range(front - 1, front + 1)
        for x in xs:
            if (x, y) in sprite:
                sprite[(x, y)] = dark if x == max(xs) else colour


# ---------------------------------------------------------------------- palettes

SKINS = {
    "light": ("f6d2b0", "dba47e"),
    "fair": ("f1c9a5", "d29c78"),
    "tan": ("d9a06e", "b07448"),
    "brown": ("a86c45", "7e4b2e"),
    "deep": ("7a4a32", "553222"),
}


def palette(skin: str, hair: str, shirt: str, trousers: str, boots: str = "5a3a28",
            hat: str = "", band: str = "", beard: str = "", belt: str = "4a3020",
            apron: str = "f1ece0") -> dict:
    """A person's colours from a few: each part's shadow and light are worked out."""
    s, s2 = SKINS[skin]
    h = hexc(hair)
    c = hexc(shirt)
    p = hexc(trousers)
    b = hexc(boots)
    pal = {
        "S": hexc(s), "s": hexc(s2), "H": hexc(s), "h": hexc(s2),
        "E": hexc("2a1c24"), "m": hexc("8e3a3a"),
        "R": h, "r": shade(h, 0.72), "Q": shade(h, 1.35),
        "C": c, "c": shade(c, 0.74), "K": shade(c, 1.25),
        "P": p, "p": shade(p, 0.74), "B": b, "b": shade(b, 0.7),
        "L": hexc(belt), "A": hexc(apron),
    }
    if hat:
        x = hexc(hat)
        pal.update({"X": x, "x": shade(x, 0.72), "Y": shade(x, 1.3),
                    "Z": hexc(band) if band else shade(x, 0.55)})
    v = hexc(beard) if beard else h
    pal.update({"V": v, "v": shade(v, 0.75)})
    return pal
