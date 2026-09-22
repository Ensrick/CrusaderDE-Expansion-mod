# Agents: read CLAUDE.md

`CLAUDE.md` is the operating manual for every agent and tool in this workspace (loop, constraints,
paths, evidence standard). `ISSUES.md` is the tracker; `installed.json` is what the user has in game.

Non-negotiables, repeated so no reader misses them: the user controls the desktop (no UI automation,
focus, input, visible launches, audible playback); only `scripts/test-headless.ps1` may start the game;
never touch a running game; Blender only `--background`; no recursive deletes; singleplayer only;
one issue per build, one build per user QA; nothing is fixed until the user confirms in game.
