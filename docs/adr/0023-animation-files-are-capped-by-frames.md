# Animation Library files are capped by frames

D21 split each catalog leaf into files of at most 100 assets, so that building an asset rewrites only its own file. A Build builds a whole file in one Blender step, and that step may use at most 8 GB (`jobs/memory.py`). In the full KK Build with NSFW on 2026-12-12, the Animation Library's `SFW/Standing/02.blend` passed 8 GB after 31 minutes and was stopped, leaving its 100 animations as Stand-ins. It held the longest Clips of the Game, "Full" at 6,960 frames and three story scenes of over 2,000 each: 29,304 frames in one file. The step's memory follows the file's frames, not its asset count: `SFW/Sitting/01.blend`, at 16,835, peaked at 4.3 GB, and every other file stayed under 3.1 GB. The Pose Library's files key one frame per asset and peaked at 1.3 GB.

So an Animation Library file also starts afresh before its frames would pass 12,000 (`FILE_FRAMES` in `builder/plan.py`), counting every member of a Height Blend, which go into the file beside it. An asset longer than that fills a file on its own. The Pose Library's files are split by count only, as before. In KK, the Animation Library grows from 51 files to 55 and its heaviest holds 11,999 frames. Rebuilt this way, the Standing leaf's seven files peaked at 1.4 to 3.8 GB, except `SFW/Standing/04.blend` at 5.6 GB: it holds "Full", one Clip of 6,960 frames, and a long Clip costs more memory per frame than many short ones. KKS's and SVS's longest Clips are to be checked against that when they are added.

## Considered Options

- **A higher memory limit (rejected)**: the 8 GB is what a machine with 16 GB can give a step and stay usable; the file would still grow with the next long Clip.
- **Fewer assets per file for animations (rejected)**: most files are light, so a lower count makes many more files to cap the few heavy ones.
- **Building a heavy file in several steps (rejected)**: the step that writes a file would still hold all of it, and a file built in parts breaks "building an asset rewrites only its own file".
