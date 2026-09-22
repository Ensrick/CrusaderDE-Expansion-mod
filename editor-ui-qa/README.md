# QA change 1: compact editor popup

This removable layer applies only to the accepted Ranger baseline with SHA-256 `0F8A60D8F40CA10A019221D5CF6A938BABEE14F8307A7C439957265B7F25721D`. It lets the user test one editor UI change without installing the combined Barracks, AI or configuration work. It leaves the original Ranger DLL untouched and refuses to activate against a different build. Retire this layer when the integrated Barracks build is accepted.

Changes:

- One 56×57 Ranger card in a 64×65 popup, with a 76×20 toggle.
- Popup and toggle appear only on the native European Units tab (`MEMode=1`, `SubMode=26`, `buildScreenID=16`).
- Ranger Barracks is hidden and disabled in the editor; its editor placement command is rejected.
- Leaving Units disarms the custom Ranger placement command.
- Leaving the editor restores the original gameplay UI geometry and scrolling.

Unchanged: world art, editor icon, mouse placement preview, animations, weapons, sound, stats, ordinary Barracks slots, existing legacy gameplay recruitment and saved identities. The expanded Barracks remains staged. The Archer mouse ghost is a separately tracked bug (`EDITOR-01`).

Install with `scripts/install-editor-ui-qa.ps1`. It refuses an open game. Automated verification uses `scripts/test-headless.ps1 -EditorUi -TimeoutSeconds 120`, creating only a fresh disposable editor map in a silent batch process. It verifies actual Noesis visibility/dimensions, tab changes, native placement cancellation, one Ranger plus one ordinary Archer, and ordinary Barracks placement.

Manual QA: open the map editor, visit Units, Buildings and Terrain; verify the compact Ranger card appears only on Units. Place a Ranger, then a normal Archer. The old Archer mouse preview is still expected until the separate cursor fix. Do not approve the Barracks expansion or artwork based on this editor-only build.

Implementation: three managed hooks on the original HUD adapter; no native detours, new unit types, global atlas edits, AI initialization or configuration extension. The small overlay uses the original placement callback and identity path.
