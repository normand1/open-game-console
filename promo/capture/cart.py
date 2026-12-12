from pathlib import Path
# Star Catch. Move the ship with Left/Right to catch falling stars.
prg=bytearray()
labels={}
refs=[]
def emit(s):prg.extend(bytes.fromhex(s))
def mark(s):labels[s]=len(prg)
def branch(op,s):
 emit(op);refs.append((len(prg),s));emit('00')
def jump(s):emit('4c');prg.extend((0xc000+labels[s]).to_bytes(2,'little'))
emit('78 d8 a2 ff 9a e8 8e 00 20 8e 01 20 2c 02 20')
for i in range(2):
 mark(i);emit('2c 02 20');branch('10',i)
emit('a9 3f 8d 06 20 a9 00 8d 06 20')
for c in [0x0c,0x21,0x30,0x13]*4+[0x0c,0x26,0x38,0x30]*4:prg.extend([0xa9,c,0x8d,7,32])
emit('a9 20 8d 06 20 a9 00 8d 06 20 a2 04 a0 00 a9 00')
mark('clear');emit('8d 07 20 c8');branch('d0','clear');emit('ca');branch('d0','clear')
emit('a9 ff a2 00')
mark('hide');emit('9d 00 02 e8');branch('d0','hide')
for i,c in enumerate([196,1,0,124,10,2,0,73,18,2,0,16]):prg.extend([169,c,141,i,2])
emit('a9 00 8d 05 20 8d 05 20 a9 14 8d 01 20')
mark('loop');emit('2c 02 20');branch('10','loop')
emit('a9 00 8d 03 20 a9 02 8d 14 40 a9 01 8d 16 40 a9 00 8d 16 40 a2 06')
mark('read');emit('ad 16 40 ca');branch('d0','read')
emit('ad 16 40 29 01');branch('f0','right');emit('ce 03 02 ce 03 02')
mark('right');emit('ad 16 40 29 01');branch('f0','fall');emit('ee 03 02 ee 03 02')
mark('fall');emit('ee 04 02 ad 04 02 c9 c4');branch('d0','loop')
emit('ad 07 02 38 ed 03 02 18 69 08 c9 11');branch('b0','miss')
emit('ad 0b 02 18 69 08 8d 0b 02')
mark('miss');emit('a9 1c 8d 04 02 ad 07 02 18 69 65 8d 07 02');jump('loop')
for j,s in refs:prg[j]=(labels[s]-j-1)%256
prg.extend(bytes(16378-len(prg)));emit('00 c0 00 c0 00 c0')
chrdata=bytes(16)+bytes.fromhex('18 18 3c 3c 7e ff 66 24 00 18 18 00 24 42 00 24 18 18 7e ff 3c 3c 66 00 18 18 7e ff 3c 3c 66 00')
Path('My Games/Star Catch.nes').write_bytes(b'NES\x1a\x01\x01'+bytes(10)+prg+chrdata.ljust(8192,b'\0'))
