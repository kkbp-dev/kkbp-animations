# kkbp-animations

Reads the animations of a user's own game install and builds Blender asset libraries from them, for characters imported with KKBP: either a Pose Library or an Animation Library.

## Language

### Games and clips

**Game**:
One supported Illusion title, identified by a fixed id: `KK`, `KKS` or `SVS`; the same ids as KKBP and kkbp-maps.
_Avoid_: title, game name

**Clip**:
One animation as the game stores it: a Unity AnimationClip on the game's body skeleton. Two Clips are the same Clip when they move the same, whatever their names.
_Avoid_: motion, anime, animation file

**Source List**:
One of the game's own lists that names Clips: the Studio List, the maker's poses, or story mode's actions. A Clip in several Source Lists is one asset.
_Avoid_: catalog, index

**Studio List**:
The Source List a Game's Studio uses to offer its Clips, giving each one a group, a category and a display name.
_Avoid_: anime list, info table

**H Position**:
One H act as the game lists it, such as missionary: a Clip for each character taking part, two or three, in each of its states (idle, weak loop, strong loop and so on).
_Avoid_: H pair, H scene, position pair

**Partner**:
Another character's Clip in the same H Position and state: the male Clip that plays with a female Clip, or the reverse. A three-character H Position gives a Clip two Partners.
_Avoid_: pair clip, counterpart

**Height Blend**:
The game's mix of a Clip's three versions (`_S`, `_M`, `_L`) by the character's height, so hands reach a chair or a table at any size. It is one asset, not three.
_Avoid_: size variant, height variant

**Variant**:
One member of a blend that isn't a Height Blend, such as an H loop's second motion pattern or story mode's run in a walk-to-run blend; an asset of its own, named after its entry plus what the blend means.
_Avoid_: pattern, sub-clip

### What a library holds

**Pose**:
An asset holding one frame of a Clip: its middle frame.
_Avoid_: pose asset, still, snapshot

**Animation**:
An asset holding a whole Clip, frame for frame.
_Avoid_: action asset, motion asset, clip asset

**Hand Shape**:
One hand of a Pose taken alone as a hand-pose asset, for the left or the right hand, or one the user made by hand in Blender. It moves the fingers only, like Studio's own hand poses.
_Avoid_: finger pose, hand preset

**Pose Library**:
An asset library of Poses built from one Game.
_Avoid_: pose pack

**Animation Library**:
An asset library of Animations built from one Game.
_Avoid_: action library, motion library

**Rig**:
The Rigify control rig KKBP gives a character it imports; the bones every Pose and Animation drives.
_Avoid_: armature, skeleton, control rig

**Posture**:
What a Pose's body is doing as a whole, such as standing, sitting, kneeling or lying; the catalog an SFW asset goes in, unless the Name Tables give it another (Battle). The Name Tables can split a Posture into sub-catalogs (Standing: Idle, Talk, Emotions, Locomotion, Actions, Posing).
_Avoid_: stance, position

**Reference Character**:
The character the Builder puts every Clip on and renders the thumbnails with. One female and one male, so each Clip is shown on a body of its own sex.
_Avoid_: preview model, mannequin, sample character

**Built-in Card**:
A character card that ships with the extension, made with the base game's own items only; the recipe a Reference Character is made from. There is one female and one male.
_Avoid_: default card, sample card, preset

**Stand-in**:
An asset in a library that isn't built yet: its name, catalog, tags and a thumbnail shipped with the extension, marked as not built, but no motion. Building it puts the asset in its place.
_Avoid_: placeholder, stub, unbuilt asset

**Apply**:
Putting a Pose or Animation from a library onto the selected KKBP character's Rig, fitted to that character's height. Applying a Stand-in builds it first.
_Avoid_: import, load, assign

### The tool

**Extractor**:
The stage that reads a Game install and fills the Bundle Folder: the Clip Bundle and the Reference Characters' Export Bundles. It never needs Blender, SB3Utility or a running game.
_Avoid_: ripper, exporter

**Builder**:
The stage that turns the Bundle Folder into a Pose Library or an Animation Library in Blender, with KKBP.
_Avoid_: importer, generator

**Clip Bundle**:
What the Extractor writes for the Builder: the decoded Clips with their Source List entries, Height Blends and Partners. The only Clip data the Builder reads.
_Avoid_: export, cache, intermediate

**Export Bundle**:
KKBP's term: the folder KKBP imports a character from. The Extractor writes one per Reference Character.
_Avoid_: character export, KKBP export

**Bundle Folder**:
The folder beside the libraries where Set Up keeps the Clip Bundle and the Reference Characters' Export Bundles, for the Builds that follow and so the next Set Up decodes only what changed.
_Avoid_: cache, work folder

**Clip Listing**:
The list that ships with the extension for each Game, of every game Clip the Source Lists name and which Clip it is merged into, so Set Up need not compare Clips it already knows.
_Avoid_: index, manifest, dedupe list

**Game Overlap**:
The list that ships with the extension of a Game's Clips that another Game has too, such as KK's poses KKS also has, so a library can leave out what the other Game's library beside it already holds.
_Avoid_: duplicates list, shared Clips

**Name Tables**:
The curated English names, tag words in every language, Posture corrections, catalogs, sub-catalogs and camera angles that give assets their names, catalogs and tags.
_Avoid_: translations, dictionary

**Set Up**:
The first run on a Game install: it extracts the Game and writes both the Pose Library and the Animation Library as Stand-ins, in minutes.
_Avoid_: install, initialise, import

**Build**:
One run that turns Stand-ins into assets: those picked in the Asset Browser, one being applied, or whole catalogs. It can be cancelled and resumed.
_Avoid_: job, export

**Build Report**:
What Set Up or a Build tells its user afterwards: what was made and skipped, and which names the Name Tables didn't know.
_Avoid_: log
