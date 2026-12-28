# Linux

Tested with KDE Plasma 6.8 on Wayland and an AMD card. Resolution, rate and text size change by themselves, and Plasma remembers what you change per layout.

- **Text size**: at 100, 125, 150, 200 and 300 % the pane's size divides evenly, so text stays sharp. The TV asks for the one in `text_size`.
- **Full screen at 4K 120 Hz with an AMD card** (not needed for a split, whose signals fit HDMI 2.0 in full colour): before kernel 7.4 the driver leaves HDMI 2.1
  switched off and sends reduced colour (4:2:0). From 7.2 on `amdgpu.dcfeaturemask=0x402` on the kernel's command line switches it on.
- **To check**: `kscreen-doctor -o` shows the mode in use.
