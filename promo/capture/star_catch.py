#!/usr/bin/env python3
"""Star Catch: a small original NES game for the promo, made from this one file.

    python3 star_catch.py OUT.nes

Left and Right move the bucket along the ground. Stars fall from the sky, four at a
time. Catch one and the score goes up, with a blip. Nothing ends the game.

It is an NROM cartridge: 16 KB of program, 8 KB of pictures, 24,592 bytes with its
header. The program is written below in 6502 assembly and put together by the small
assembler in this file. The pictures are drawn in text or worked out with sums.
"""
import re
import sys
from pathlib import Path

# ----------------------------------------------------------------- a small assembler

MODES = {
    "LDA": {"imm": 0xA9, "zp": 0xA5, "zpx": 0xB5, "abs": 0xAD, "absx": 0xBD, "absy": 0xB9, "indy": 0xB1},
    "LDX": {"imm": 0xA2, "zp": 0xA6, "abs": 0xAE},
    "LDY": {"imm": 0xA0, "zp": 0xA4, "abs": 0xAC},
    "STA": {"zp": 0x85, "zpx": 0x95, "abs": 0x8D, "absx": 0x9D, "absy": 0x99, "indy": 0x91},
    "STX": {"zp": 0x86, "abs": 0x8E},
    "STY": {"zp": 0x84, "abs": 0x8C},
    "ADC": {"imm": 0x69, "zp": 0x65, "zpx": 0x75, "abs": 0x6D, "absx": 0x7D},
    "SBC": {"imm": 0xE9, "zp": 0xE5, "zpx": 0xF5, "abs": 0xED, "absx": 0xFD},
    "CMP": {"imm": 0xC9, "zp": 0xC5, "zpx": 0xD5, "abs": 0xCD, "absx": 0xDD},
    "CPX": {"imm": 0xE0, "zp": 0xE4},
    "CPY": {"imm": 0xC0, "zp": 0xC4},
    "AND": {"imm": 0x29, "zp": 0x25},
    "ORA": {"imm": 0x09, "zp": 0x05},
    "EOR": {"imm": 0x49, "zp": 0x45},
    "INC": {"zp": 0xE6, "zpx": 0xF6, "abs": 0xEE},
    "DEC": {"zp": 0xC6, "zpx": 0xD6, "abs": 0xCE},
    "ASL": {"acc": 0x0A, "zp": 0x06},
    "LSR": {"acc": 0x4A, "zp": 0x46},
    "ROL": {"acc": 0x2A, "zp": 0x26},
    "BIT": {"zp": 0x24, "abs": 0x2C},
    "JMP": {"abs": 0x4C},
    "JSR": {"abs": 0x20},
}
IMPLIED = {"RTS": 0x60, "RTI": 0x40, "CLC": 0x18, "SEC": 0x38, "SEI": 0x78, "CLD": 0xD8, "TAX": 0xAA,
           "TAY": 0xA8, "TXA": 0x8A, "TYA": 0x98, "TXS": 0x9A, "PHA": 0x48, "PLA": 0x68, "INX": 0xE8,
           "INY": 0xC8, "DEX": 0xCA, "DEY": 0x88, "NOP": 0xEA}
BRANCHES = {"BNE": 0xD0, "BEQ": 0xF0, "BCC": 0x90, "BCS": 0xB0, "BPL": 0x10, "BMI": 0x30}


def assemble(source: str, origin: int, symbols: dict) -> bytes:
    """Two passes: the first gives every label its address, the second writes bytes."""
    symbols = dict(symbols)

    def value(text: str, final: bool):
        text = text.strip()
        if text.startswith("<"):
            found = value(text[1:], final)
            return None if found is None else found & 0xFF
        if text.startswith(">"):
            found = value(text[1:], final)
            return None if found is None else found >> 8
        text = re.sub(r"\$([0-9A-Fa-f]+)", r"0x\1", text)
        try:
            return int(eval(text, {"__builtins__": {}}, symbols))
        except NameError:
            if final:
                raise
            return None  # a label further down: an address, so two bytes

    def operand(mnemonic: str, text: str, final: bool):
        """(mode, value) for an instruction's operand."""
        text = text.strip()
        table = MODES[mnemonic]
        if text in ("", "A"):
            return "acc", 0
        if text.startswith("#"):
            return "imm", value(text[1:], final)
        indirect = re.fullmatch(r"\((.+)\),\s*Y", text)
        if indirect:
            return "indy", value(indirect[1], final)
        indexed = re.fullmatch(r"(.+),\s*([XY])", text)
        if indexed:
            found = value(indexed[1], final)
            short = "zp" + indexed[2].lower()
            if found is not None and found < 0x100 and short in table:
                return short, found
            return "abs" + indexed[2].lower(), found
        found = value(text, final)
        if found is not None and found < 0x100 and "zp" in table:
            return "zp", found
        return "abs", found

    lines = []
    for raw in source.splitlines():
        line = raw.split(";")[0].strip()
        if line:
            lines.append(line)

    out = bytearray()
    chosen = {}  # line number -> the mode the first pass chose, kept by the second
    for final in (False, True):
        out = bytearray()
        for number, line in enumerate(lines):
            here = origin + len(out)
            named = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)", line)
            if named:  # a name for a number: a place in memory
                symbols[named[1]] = value(named[2], True)
                continue
            label = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
            if label:
                if not final:
                    assert label[1] not in symbols, f"{label[1]} is there twice"
                    symbols[label[1]] = here
                line = label[2]
                if not line:
                    continue
            mnemonic, _, rest = line.partition(" ")
            mnemonic = mnemonic.upper()
            if mnemonic == ".BYTE":
                for part in rest.split(","):
                    out.append((value(part, final) or 0) & 0xFF)
            elif mnemonic in IMPLIED and not rest.strip():
                out.append(IMPLIED[mnemonic])
            elif mnemonic in BRANCHES:
                target = value(rest, final)
                step = 0 if target is None else target - (here + 2)
                assert -128 <= step <= 127, f"{line}: too far"
                out += bytes([BRANCHES[mnemonic], step & 0xFF])
            elif mnemonic in MODES:
                mode, found = operand(mnemonic, rest, final)
                mode = chosen.setdefault(number, mode)
                assert mode in MODES[mnemonic], f"{line}: no {mode} form"
                out.append(MODES[mnemonic][mode])
                found = found or 0
                if mode in ("abs", "absx", "absy"):
                    out += bytes([found & 0xFF, found >> 8])
                elif mode != "acc":
                    out.append(found & 0xFF)
            else:
                raise SystemExit(f"What is \"{line}\"?")
    return bytes(out)


# ------------------------------------------------------------------------ the pictures

def tile(rows) -> bytes:
    """Eight rows of eight characters, '.' or 1 to 3, as one tile of the NES's two planes."""
    rows = [row.ljust(8, ".")[:8].replace("#", "1") for row in rows]
    rows += ["........"] * (8 - len(rows))
    low, high = bytearray(), bytearray()
    for row in rows:
        a = b = 0
        for char in row:
            colour = 0 if char == "." else int(char)
            a = a << 1 | colour & 1
            b = b << 1 | colour >> 1
        low.append(a)
        high.append(b)
    return bytes(low + high)


def cut(rows, width: int, height: int):
    """A bigger picture as tiles, a row of tiles at a time."""
    return [[r[x:x + 8] for r in rows[y:y + 8]] for y in range(0, height, 8) for x in range(0, width, 8)]


FONT = {
    "S": [".#####..", "##...##.", "##......", ".#####..", ".....##.", "##...##.", ".#####.."],
    "T": [".######.", "...##...", "...##...", "...##...", "...##...", "...##...", "...##..."],
    "A": ["..###...", ".##.##..", "##...##.", "##...##.", "#######.", "##...##.", "##...##."],
    "R": ["######..", "##...##.", "##...##.", "######..", "##.##...", "##..##..", "##...##."],
    "C": [".#####..", "##...##.", "##......", "##......", "##......", "##...##.", ".#####.."],
    "H": ["##...##.", "##...##.", "##...##.", "#######.", "##...##.", "##...##.", "##...##."],
    "O": [".#####..", "##...##.", "##...##.", "##...##.", "##...##.", "##...##.", ".#####.."],
    "E": ["#######.", "##......", "##......", "#####...", "##......", "##......", "#######."],
    "0": [".#####..", "##...##.", "##..###.", "##.#.##.", "###..##.", "##...##.", ".#####.."],
    "1": ["...##...", "..###...", "...##...", "...##...", "...##...", "...##...", ".######."],
    "2": [".#####..", "##...##.", ".....##.", "...###..", ".###....", "##......", "#######."],
    "3": [".#####..", "##...##.", ".....##.", "..####..", ".....##.", "##...##.", ".#####.."],
    "4": ["...###..", "..####..", ".##.##..", "##..##..", "#######.", "....##..", "....##.."],
    "5": ["#######.", "##......", "######..", ".....##.", ".....##.", "##...##.", ".#####.."],
    "6": [".#####..", "##......", "######..", "##...##.", "##...##.", "##...##.", ".#####.."],
    "7": ["#######.", ".....##.", "....##..", "...##...", "..##....", "..##....", "..##...."],
    "8": [".#####..", "##...##.", "##...##.", ".#####..", "##...##.", "##...##.", ".#####.."],
    "9": [".#####..", "##...##.", "##...##.", ".######.", ".....##.", ".....##.", ".#####.."],
}

# The left half of each sprite: the right half is the same tiles, mirrored by the NES.
STAR = [
    ".......1",
    "......12",
    "......12",
    ".....123",
    ".....123",
    "11111233",
    "12222333",
    ".1223333",
    "..123333",
    "...12333",
    "...12333",
    "..123333",
    "..123322",
    ".1232211",
    ".12211..",
    ".111....",
]
BUCKET = [
    "........",
    "........",
    ".1111111",
    "13333333",
    "13333333",
    ".1111111",
    ".1222222",
    ".1222222",
    ".1223122",
    ".1223122",
    ".1222222",
    ".1222122",
    "..122211",
    "..122222",
    "...12222",
    "....1111",
]


def big(letter: str):
    """A letter of the font at twice the size, with a shadow down and to the right."""
    small = [row.ljust(8, ".") for row in FONT[letter]] + ["........"]
    lit = [[small[y // 2][x // 2] == "#" for x in range(16)] for y in range(16)]
    rows = []
    for y in range(16):
        row = ""
        for x in range(16):
            if lit[y][x]:
                row += "1"
            elif x and y and lit[y - 1][x - 1]:
                row += "2"
            else:
                row += "."
        rows.append(row)
    return rows


def moon():
    rows = []
    for y in range(16):
        row = ""
        for x in range(16):
            inside = (x - 7.5) ** 2 + (y - 7.5) ** 2 <= 7.4 ** 2
            bitten = (x - 11.0) ** 2 + (y - 5.0) ** 2 <= 6.2 ** 2
            edge = (x - 7.5) ** 2 + (y - 7.5) ** 2 > 5.6 ** 2
            row += "." if not inside or bitten else ("2" if edge else "1")
        rows.append(row)
    return rows


TILES = [tile([])]
NAMES = {}


def add(name: str, tiles) -> int:
    NAMES[name] = len(TILES)
    TILES.extend(tile(t) for t in tiles)
    return NAMES[name]


for letter in "STARCHOE":
    add(letter, [FONT[letter]])
for digit in "0123456789":
    add(digit, [FONT[digit]])
add("dot", [["........", "........", "........", "...1....", "........"]])
add("plus", [["........", "...2....", "...2....", ".22122..", "...2....", "...2...."]])
add("moon", cut(moon(), 16, 16))
add("hill_up", [["".join("1" if y >= 7 - x else "." for x in range(8)) for y in range(8)]])
add("hill_down", [["".join("1" if y >= x else "." for x in range(8)) for y in range(8)]])
add("hill", [["11111111"] * 8])
add("grass", [["33333333", "33333333", "32323232", "22222222", "22222222", "22212222", "22222222", "22222221"]])
add("ground", [["22222222", "22222122", "22222222", "21222222", "22222222", "22222212", "22222222", "22122222"]])
for letter in "STARCH":
    add("big" + letter, cut(big(letter), 16, 16))
add("star", cut(STAR, 8, 16))
add("bucket", cut(BUCKET, 8, 16))


# -------------------------------------------------------------------------- the screen

def screen() -> bytes:
    """The one background: a title, the word SCORE, a sky of small stars, a moon, hills
    and the ground. 960 tiles, then the 64 bytes that say which palette each 16 by 16
    pixels has."""
    names = [[0] * 32 for _ in range(30)]
    palettes = [[0] * 16 for _ in range(15)]

    seed = 0x2F
    for _ in range(70):  # small stars, where nothing else will be
        seed = (seed * 73 + 41) % 251
        column = seed % 32
        seed = (seed * 73 + 41) % 251
        row = 6 + seed % 15
        names[row][column] = NAMES["plus"] if seed % 4 == 0 else NAMES["dot"]

    for i, letter in enumerate("STAR CATCH"):
        if letter != " ":
            first = NAMES["big" + letter]
            column = 6 + 2 * i
            names[2][column], names[2][column + 1] = first, first + 1
            names[3][column], names[3][column + 1] = first + 2, first + 3
    for column in range(16):
        palettes[1][column] = 3

    for i, letter in enumerate("SCORE"):
        names[5][11 + i] = NAMES[letter]
    for column in range(11, 20):
        names[4][column] = names[6][column] = 0

    first = NAMES["moon"]
    names[8][26], names[8][27], names[9][26], names[9][27] = first, first + 1, first + 2, first + 3
    palettes[4][13] = 1

    for row in (22, 23):  # far hills: a row of them, two tiles high
        for column in range(32):
            names[row][column] = 0
    for left, tall in ((1, 2), (9, 1), (14, 2), (22, 1), (26, 2)):
        if tall == 2:
            names[22][left + 1], names[22][left + 2] = NAMES["hill_up"], NAMES["hill_down"]
            names[23][left], names[23][left + 3] = NAMES["hill_up"], NAMES["hill_down"]
            names[23][left + 1] = names[23][left + 2] = NAMES["hill"]
        else:
            names[23][left], names[23][left + 1] = NAMES["hill_up"], NAMES["hill_down"]
    for column in range(32):
        names[24][column] = NAMES["grass"]
        for row in range(25, 30):
            names[row][column] = NAMES["ground"]
    for row in range(11, 15):
        for column in range(16):
            palettes[row][column] = 2

    attributes = bytearray()
    for y in range(0, 16, 2):
        for x in range(0, 16, 2):
            def at(by, bx):
                return palettes[by][bx] if by < 15 else 0
            attributes.append(at(y, x) | at(y, x + 1) << 2 | at(y + 1, x) << 4 | at(y + 1, x + 1) << 6)
    return bytes(tile for row in names for tile in row) + bytes(attributes)


PALETTES = bytes([
    0x0C, 0x30, 0x28, 0x1C,   # the sky: white, a yellow that twinkles
    0x0C, 0x38, 0x28, 0x18,   # the moon
    0x0C, 0x1B, 0x1A, 0x2A,   # hills and ground
    0x0C, 0x28, 0x06, 0x30,   # the title
    0x0C, 0x18, 0x28, 0x38,   # a falling star
    0x0C, 0x0F, 0x26, 0x30,   # the bucket
    0x0C, 0x30, 0x30, 0x30,   # the score's digits
    0x0C, 0x0F, 0x0F, 0x0F,
])

# ------------------------------------------------------------------------- the program

PROGRAM = """
flag = $00      ; set by the picture's end: time for a frame
frame = $01
pad = $02       ; A B Select Start Up Down Left Right, from the top bit
rng = $03
ones = $04
tens = $05
px = $06        ; the bucket's left edge
tw = $07        ; the colour the small stars twinkle with
tmp = $08
src = $0A
sx = $10        ; four stars: left edge, top, speed
sy = $14
ss = $18

reset:
  SEI
  CLD
  LDX #$40
  STX $4017
  LDX #$FF
  TXS
  INX
  STX $2000
  STX $2001
  STX $4010
  BIT $2002
vb1:
  BIT $2002
  BPL vb1
  TXA
clear:
  STA $00,X
  INX
  BNE clear
  LDA #$FF
hide:
  STA $0200,X
  INX
  BNE hide
vb2:
  BIT $2002
  BPL vb2

  LDA #$3F
  STA $2006
  LDA #$00
  STA $2006
  LDX #0
colours:
  LDA palettes,X
  STA $2007
  INX
  CPX #32
  BNE colours

  LDA #$20
  STA $2006
  LDA #$00
  STA $2006
  LDA #<picture
  STA src
  LDA #>picture
  STA src+1
  LDX #4
  LDY #0
paint:
  LDA (src),Y
  STA $2007
  INY
  BNE paint
  INC src+1
  DEX
  BNE paint

  LDA #120
  STA px
  LDA #$5B
  STA rng
  LDX #3
first:
  JSR respawn
  LDA starts,X
  STA sy,X
  DEX
  BPL first
  LDA #$01
  STA $4015
  LDA #$28
  STA tw
  JSR draw
  LDA #$80
  STA $2000
  LDA #$1E
  STA $2001

main:
  LDA flag
  BEQ main
  LDA #0
  STA flag
  INC frame

  LDA #1
  STA $4016
  LDA #0
  STA $4016
  LDX #8
buttons:
  LDA $4016
  LSR A
  ROL pad
  DEX
  BNE buttons

  LDA pad
  AND #$02
  BEQ not_left
  LDA px
  SEC
  SBC #3
  CMP #8
  BCS left_ok
  LDA #8
left_ok:
  STA px
not_left:
  LDA pad
  AND #$01
  BEQ not_right
  LDA px
  CLC
  ADC #3
  CMP #233
  BCC right_ok
  LDA #232
right_ok:
  STA px
not_right:

  LDA frame
  AND #$10
  BEQ dim
  LDA #$30
  BNE lit
dim:
  LDA #$28
lit:
  STA tw

  LDX #3
star:
  LDA sy,X
  CLC
  ADC ss,X
  STA sy,X
  CMP #158
  BCC next
  CMP #182
  BCS low
  LDA sx,X
  SEC
  SBC px
  CLC
  ADC #14
  CMP #29
  BCS next
  JSR caught
  JSR respawn
  JMP next
low:
  CMP #196
  BCC next
  JSR respawn
next:
  DEX
  BPL star

  JSR draw
  JMP main

respawn:          ; star X starts again at the top, somewhere new
  JSR random
  AND #$7F
  STA tmp
  JSR random
  AND #$3F
  CLC
  ADC tmp
  ADC #20
  STA sx,X
  JSR random
  AND #$01
  CLC
  ADC #1
  STA ss,X
  LDA #30
  STA sy,X
  RTS

random:
  LDA rng
  ASL A
  BCC no_tap
  EOR #$1D
no_tap:
  STA rng
  RTS

caught:
  INC ones
  LDA ones
  CMP #10
  BNE blip
  LDA #0
  STA ones
  INC tens
  LDA tens
  CMP #10
  BNE blip
  LDA #0
  STA tens
blip:
  LDA #$87
  STA $4000
  LDA #$8B
  STA $4001
  LDA #$C0
  STA $4002
  LDA #$08
  STA $4003
  RTS

draw:             ; the bucket, the score and the stars, into the copy of the sprites
  LDA #175
  STA $0200
  STA $0204
  LDA #183
  STA $0208
  STA $020C
  LDA #T_BUCKET
  STA $0201
  STA $0205
  LDA #T_BUCKET+1
  STA $0209
  STA $020D
  LDA #$01
  STA $0202
  STA $020A
  LDA #$41
  STA $0206
  STA $020E
  LDA px
  STA $0203
  STA $020B
  CLC
  ADC #8
  STA $0207
  STA $020F

  LDA #39
  STA $0210
  STA $0214
  LDA tens
  CLC
  ADC #T_DIGIT
  STA $0211
  LDA ones
  CLC
  ADC #T_DIGIT
  STA $0215
  LDA #$02
  STA $0212
  STA $0216
  LDA #136
  STA $0213
  LDA #144
  STA $0217

  LDX #3
  LDY #24
each:
  LDA sy,X
  STA $0200,Y
  STA $0204,Y
  CLC
  ADC #8
  STA $0208,Y
  STA $020C,Y
  LDA #T_STAR
  STA $0201,Y
  STA $0205,Y
  LDA #T_STAR+1
  STA $0209,Y
  STA $020D,Y
  LDA #$00
  STA $0202,Y
  STA $020A,Y
  LDA #$40
  STA $0206,Y
  STA $020E,Y
  LDA sx,X
  STA $0203,Y
  STA $020B,Y
  CLC
  ADC #8
  STA $0207,Y
  STA $020F,Y
  TYA
  CLC
  ADC #16
  TAY
  DEX
  BPL each
  RTS

nmi:              ; the picture has ended: send the sprites and the twinkle
  PHA
  LDA #$00
  STA $2003
  LDA #$02
  STA $4014
  LDA #$3F
  STA $2006
  LDA #$02
  STA $2006
  LDA tw
  STA $2007
  LDA #$00
  STA $2006
  STA $2006
  STA $2005
  STA $2005
  LDA #$80
  STA $2000
  LDA #1
  STA flag
  PLA
irq:
  RTI

starts:
  .byte 30, 70, 110, 140
"""


def build() -> bytes:
    data = PALETTES + screen()
    symbols = {"T_BUCKET": NAMES["bucket"], "T_STAR": NAMES["star"], "T_DIGIT": NAMES["0"]}
    # The data goes after the program: find the program's length first.
    length = len(assemble(PROGRAM, 0xC000, dict(symbols, palettes=0xC000, picture=0xC000)))
    symbols["palettes"] = 0xC000 + length
    symbols["picture"] = symbols["palettes"] + len(PALETTES)
    code = assemble(PROGRAM, 0xC000, symbols)
    assert len(code) == length
    program = bytearray(code + data)
    assert len(program) <= 0x3FFA, "the program is too long"
    labels = {}
    for name in ("nmi", "reset", "irq"):  # where the NES starts, and goes at each picture's end
        offset = assemble(PROGRAM + f"\n  .byte <{name}, >{name}\n", 0xC000, symbols)[-2:]
        labels[name] = offset
    program += bytes(0x3FFA - len(program)) + labels["nmi"] + labels["reset"] + labels["irq"]
    pictures = b"".join(TILES)
    assert len(pictures) <= 4096
    header = b"NES\x1a" + bytes([1, 1, 0, 0]) + bytes(8)
    return header + bytes(program) + pictures.ljust(8192, b"\0")


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "Star Catch.nes")
    out.parent.mkdir(parents=True, exist_ok=True)
    rom = build()
    out.write_bytes(rom)
    print(f"{out}: {len(rom)} bytes, {len(TILES)} tiles")
