# Full colour (4:4:4) for the second window. Detour in front of the scaler chip's size function (0x4000312c), reached through LG's pointer
# at 0x5025530c; it lies in unused fast memory at 0x4001ff00 (LG's code ends at 0x4001fef8). Runs before the function's own "entry", in the
# caller's register window: a11 = format record of the window, a12 and a13 are free.
# Assemble: xtensa-lx106-elf-as --no-transform -o c.o colour.S; xtensa-lx106-elf-objcopy -O binary -j .text c.o c.bin  -> "code" in tv/scaler.py
    .text
    .align 4
orig: .word 0x4000312c, 0, 0, 0
    l32i.n a12, a11, 4
    extui  a12, a12, 8, 4       # source path: only 4, the second window of a split ...
    bnei   a12, 4, 1f
    l32i.n a12, a11, 16
    bbci   a12, 17, 1f          # ... and only while "pipOn"
    l32i.n a12, a11, 12
    movi   a13, 0x2a8           # ippIn, ippOut, ndOut, sreOut = 2 (4:4:4); 0x154 would be 4:2:2
    or     a12, a12, a13
    s32i.n a12, a11, 12
    l32i.n a12, a11, 40
    movi   a13, -505            # pfbc Y and C = 0: frame buffer not compressed (4:4:4 with compression reaches only 45 frames/s)
    and    a12, a12, a13
    s32i.n a12, a11, 40
1:  l32r   a12, orig
    jx     a12
    .align 4
