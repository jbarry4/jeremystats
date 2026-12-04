Root Canal, the Halo workflow in 3D (2026-12-01)

What it is: one 12-second turn (loops) of every event in Root Canal's Ambiguous workflow with the Halo,
"Ambiguous Dataset (Optimized Parameters/Snap)" v5 (6fa7fef7b7a3), the workflow the Halo set comes from.
Axes are Root Canal's three numbers: max amplitude (uV), HF power 240-420 Hz (dB), half-width (ms).
The DS and IED borders (5% grace snaps) are drawn as tinted cages.

Calls (5,097 events drawn; 3 lack a number):
  DS inside the DS border 4,381 | DS captured by the DS halo 352  -> the Halo set, 4,733
  IED inside the IED border 137 | IED captured by the IED halo 17
  BT inside both borders 79 | BT in the extended zone 106 | outside both halos 25

Files
  RootCanal_Halo_3D_rotation.mp4        1920 x 1080, 30 fps, for slides
  RootCanal_Halo_3D_rotation.gif        960 x 540, 15 fps, for quick viewing
  RootCanal_Halo_3D_rotation_still.png  the first frame
  code/rc3d_rotation.py                 python rc3d_rotation.py OUT_DIR (reads Jarvis's artifact store, needs ffmpeg)
