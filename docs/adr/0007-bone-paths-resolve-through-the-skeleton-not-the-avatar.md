# Bone paths resolve through the skeleton's Transform tree, not the Avatar

A Clip binds each curve to a bone by the CRC32 of the bone's path below `p_cf_body_bone`. The Avatar `cf_body_00Avatar` carries a table of those hashes, and SB3Utility names bones through it, but the table lacks the 17 `cf_pv_*` IK pivots that Clips animate and lists 50 paths that aren't bones. The Extractor instead hashes the paths of the skeleton's own Transform tree, which names every body binding. It decodes the pivots too (the retarget doesn't use them yet), and drops the bindings only the low-poly skeleton `p_cf_body_bone_low` has, as the game does on the full one.

## Consequences

- The decoder's output differs from the SB3Utility harness's FBX on the `cf_pv_*` bones; the comparison with the harness leaves them out.
