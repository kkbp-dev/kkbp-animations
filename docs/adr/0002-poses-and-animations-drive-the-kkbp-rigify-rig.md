# Poses and Animations drive KKBP's Rigify rig

The keyframes in both libraries are on the controls of the Rig KKBP builds (its default "Import for: Blender (Rigify)"), not on the game's own bones. Blender's own pose library then applies, blends and flips Poses with no code of ours, as the legacy Pose library 2.0 did, and KKBP's Import Animation targets the same controls. Characters imported as a plain FK armature or for FBX export aren't covered; a second action slot keyed on the game's bones could add them later.
