# SC2 Templar lord reaction videos: offline handoff

The owner's Crusader 2 install contains six native Templar Bink reactions under
`assets/videos/overlord/te_*.bik`. All six decode completely with FFmpeg 7.1:
`anger`, `happy`, `nervous`, `neutral`, `sad`, and `taunt`. They are 331×258,
25 fps, video-only clips lasting 3.64–6.44 seconds. Their SHA256 hashes and
stream properties are recorded in the local ignored
`output/sc2-templar-lord-media/video-candidate-v1/manifest.json`.

Firefly's installed
`Stronghold Crusader Definitive Edition_Data/StreamingAssets/CustomMediaExample/ReadMe.txt`
requires four reaction files at 348×348 in WebM with VP8 video. Its supplied
example files are also video-only, despite its encoding command mentioning
Vorbis audio. The candidate preserves the donor's 25 fps instead of inventing
duplicate frames to match the 30 fps examples.

| DE CustomMedia role | SC2 source | Staged result |
| --- | --- | --- |
| `angry.webm` | `te_anger.bik` | 4.00 s, 348×348 VP8 |
| `happy.webm` | `te_happy.bik` | 4.48 s, 348×348 VP8 |
| `neutral.webm` | `te_neutral.bik` | 4.28 s, 348×348 VP8 |
| `sad.webm` | `te_sad.bik` | 3.64 s, 348×348 VP8 |

These four candidates and one-second stills are staged in
`output/sc2-templar-lord-media/video-candidate-v1/`. The square crop follows
Firefly's `scale=348:348:force_original_aspect_ratio=increase,crop=348:348`
recipe. I inspected all four stills: the Templar's helmet, face, shield-side
armour and chest cross remain in frame. All donor and resulting video frames
decoded without FFmpeg errors. This is a still-frame check only; inspect the
full motion and lord dialog timing during visible QA. `te_nervous.bik` and
`te_taunt.bik` remain indexed in the manifest as optional references, since
DE's documented custom-media contract has no fifth/sixth video role.

Reproduce on this machine without game or UI launch:

```powershell
py -3.13 scripts/stage-sc2-templar-lord-videos.py --ffmpeg '.deps\ffmpeg\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe'
```

Pass `--donor-dir`, `--de-example-dir`, or `--output-dir` for a different
installation. `--force` overwrites only this candidate's four WebMs, four
previews and manifest; it does not delete directories. FFmpeg runs at
BelowNormal process priority on Windows and is limited to two threads. The
local FFmpeg came from `imageio-ffmpeg` 0.6.0, installed into ignored `.deps`;
any build with Bink decoding and `libvpx` encoding can be supplied. The script
checks all six donor hashes, the four DE examples, the four encoded streams,
dimensions, and complete decode before writing the manifest.

For the first Templar custom lord, Claude can pair these local files with the
voice mapping in `SC2_TEMPLAR_LORD_AUDIO_HANDOFF.md`, the avatar and
`.lordjson`, and a validated `.aivjson`. The `CustomMedia` folder must have
the **exact lord name** used by the custom lord, per the installed Firefly
ReadMe. Keep all donor and converted videos local under ignored `output/`;
none is committed to Git. No media has been installed or tested by the game.
