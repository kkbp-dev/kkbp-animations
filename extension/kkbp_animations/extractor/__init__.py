"""The Extractor: reads a Game install and fills the Bundle Folder. Never imports bpy.

    from kkbp_animations.extractor.extract import Options, extract
    extract("path/to/Koikatsu", "path/to/Bundle Folder", Options(nsfw=False, characters=...))

Imports only the standard library at the top; numpy, Pillow and UnityPy are loaded by the modules that
need them (UnityPy by unity.py alone), so the package can be imported before its dependencies are.
"""
