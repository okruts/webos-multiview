# Up to four HDMI inputs in one frame: the pieces of code in the scaler chip (O22N, firmware 7362-0xf5701f4e). They lie in unused fast memory
# at 0x4001ff3c, right behind scaler-colour.S, and end before 0x4001fffc. The words are in tv/compose.py ("code").
# Those that stand in front of one of LG's functions run before its own "entry", in the caller's register window: a10 and a11 are its arguments,
# a12 and a13 are free. a10 / a11 = the record of a window ("way") unless something else is said: +4 bits 8-11 = its source path.
# Assemble: xtensa-lx106-elf-as --no-transform -o c.o scaler-compose.S; xtensa-lx106-elf-objcopy -O binary -j .text c.o c.bin
    .text
    .align 4

# 0x4001ff3c "store2": 0x40005728 begins with a jump to here. The main picture's second pair of writers gets its address from the second description
# too, like "store" at the end does it for the first. (One word is changed there, not the call behind it, which lies across two: the chip runs
# this code for every picture and must never see half of a change.) a5 = the description of LG's frame buffer.
store2:
    movi.n  a13, 0                  # what the jump has replaced
    mov.n   a12, a6
    addmi   a11, a5, 0x200
    .byte   0x46, 0xfa, 0x95        # j 0x40005730
    .align  4
    .space  20

# 0x4001ff5c "format": instead of the size function 0x4000312c, for ways 1 and 2. Everything as the main window has it.
format:
    l32i.n  a12, a11, 4
    movi.n  a13, 1                  # 0 with 8 bit frames ("eight" in compose.py)
    slli    a13, a13, 18
    or      a12, a12, a13
    s32i.n  a12, a11, 4             # 10 bit
    l32i.n  a12, a11, 12
    movi    a13, 0x2a8
    or      a12, a12, a13
    s32i.n  a12, a11, 12            # 4:4:4 from end to end
    l32i.n  a12, a11, 40
    movi    a13, -505
    and     a12, a12, a13
    s32i.n  a12, a11, 40            # not compressed: only then a picture can be written to any place of a frame
    l32i.n  a12, a11, 48
    movi    a13, -64
    and     a12, a12, a13
    s32i.n  a12, a11, 48
    .byte   0xc1, 0xde, 0xff        # l32r a12, 0x4001ff00: the address 0x4000312c, from scaler-colour.S
    jx      a12
    .align  4

frame: .word 0x08700f00             # height << 16 | width of the whole frame
own:   .word 0                      # and of the main picture: written by load()

# 0x4001ff94: 0x40003718 begins with a jump to here ("show"). All sizes behind the capture are worked out from "ippOut" by a row of functions in the
# main window's task. For the first of them the main picture is as large as the whole frame, when it comes from HDMI.
whole:
    l32i.n  a12, a10, 4
    extui   a12, a12, 8, 4
    bnez    a12, 1f                 # source path 0 only
    l32i.n  a12, a10, 0
    extui   a12, a12, 20, 8
    bnei    a12, 16, 1f             # source type HDMI only
    l32r    a12, frame
    s32i    a12, a10, 0x1a0         # ippOut
1:  entry   a1, 32                  # what the jump has replaced
    .byte   0x86, 0xda, 0x8d        # j 0x4000371b

# 0x4001ffb0: 0x400161a8 begins with a jump to here. From there on it is about the capture side again, which needs the picture's own size.
back:
    l32i.n  a12, a10, 4
    extui   a12, a12, 8, 4
    bnez    a12, 1f
    l32i.n  a12, a10, 0
    extui   a12, a12, 20, 8
    bnei    a12, 16, 1f
    l32r    a12, own
    s32i    a12, a10, 0x1a0
1:  entry   a1, 32
    .byte   0x86, 0x77, 0xd8        # j 0x400161ab

# 0x4001ffcc "which": LG's pointer to the size function leads here while way 2 is on. Way 2 goes to "format", everything else on to LG's function
# (or to scaler-colour.S when the second window shows an input: "second" in compose.py).
which:
    l32i.n  a12, a11, 4
    extui   a12, a12, 8, 4
    bnei    a12, 2, 1f
    j       format
1:  .byte   0xc1, 0xca, 0xff        # l32r a12, 0x4001ff00
    jx      a12
    .align  4

# 0x4001ffe0 "next": way 2 takes its next picture. Called at the end of its own task, and once per main picture to get it going.
next:
    entry   a1, 32
    .byte   0xa1, 0x90, 0x08        # l32r a10, 0x3ffe2224: way 2's event flags
    .byte   0xb1, 0xca, 0x00        # l32r a11, 0x3ffe0310: "start"
    .byte   0x81, 0x7f, 0x02        # l32r a8, 0x3ffe09e8: LG's function that sets flags
    callx8  a8
    movi.n  a2, 0
    retw.n
    .align  4

# 0x4001fff4 "store": called at 0x400056ea instead of 0x4000e694, which writes the main picture's addresses. a11 = the description of its frame
# buffer: here the second one, 0x200 further on, which begins at the main picture's pane.
store:
    addmi   a11, a11, 0x200
    .byte   0x46, 0xa6, 0xb9        # j 0x4000e694
    .align  4

# 0x5028dd38 "guard", not in the fast memory but in LG's function for message 0x59 (where the memory for the frame's colour is, and how much), in place of
# the lines that print debug texts. 0x5028dd28 jumps to 0x5028dd40. a7 = the message, a3 = what the function returns. See guard() in compose.py.
regs:  .word 0xcc8c2b00
place: .word 0                      # the frame's brightness, written by guard()
guard:
    l32i.n  a4, a7, 16
    bnez.n  a4, 1f                  # there is memory
    l32r    a5, regs
    l32r    a4, place
    s32i    a4, a5, 0x2c            # main picture: two pairs of writers
    s32i    a4, a5, 0xcc
    s32i    a4, a5, 0x30c
    s32i    a4, a5, 0x3ac
    addmi   a5, a5, 0x600
    s32i    a4, a5, 0x6c            # way 2
    s32i    a4, a5, 0xac            # way 3
    s32i    a4, a5, 0xcc            # way 1
    s32i    a4, a5, 0x34c
    s32i    a4, a5, 0x38c
    s32i    a4, a5, 0x3ac
    memw
1:  mov.n   a2, a3
    retw.n
