# Bugz: MIDI CC map (the real pedal's chart, for players who know it)

The MPC gives effects no MIDI, so Bugz has no MIDI input and no MIDI page. Our knob values are 0..127 like the pedal's
own CC values, so a number you know from the chart is the number on the screen. Source: the Syntax Error 2 manual v1.01,
"MIDI implementation" (reference copy: `briefs/Bugz-ref/se2.txt`).

| Pedal command | CC | Range on the pedal | Bugz parameter | Note |
|---|---|---|---|---|
| SAMPLE | 50 | 0-127 | A Samp | |
| PARAM1 / 2 / 3 | 51 / 52 / 53 | 0-127 | B / X / Y (Param 1 / 2 / 3) | meaning depends on the mode |
| PITCH | 54 | 0-127 | Pitch | 0..127 = -12..+12 semitones (we snap to whole semitones) |
| PITCH MIX | 55 | 0-127 | P.Mix | |
| VOLUME | 56 | 0-127 | Volume (parameter 0) | 64 is unity (the pedal's 50 %) |
| TONE | 57 | 0-127 | Tone | 64 is flat |
| MIX | 58 | 0-127 | Mix | |
| MODE SELECT | 59 | 0-127 (0..7 = modes 1..8 on the Venture pedals) | Mode | choice 0..5 = Stretch, Air, Ring, Cube, Freq, Wave |
| SEQ STEP A..D | 80-83 | 0-127 | Step A..D | |
| SEQ ASSIGN | 84 | 0-9 | Target | our reading of the ten: Samp, Param 1, 2, 3, Pitch, P.Mix, Vol, Tone, Mix, Off (the manual lists none) |
| SEQ RUNNING | 85 | 0-64 off, 65-127 on | Run | a switch |
| SEQ RATE | 86 | 0-127 = 0-1023 | Rate | the screen shows the 0-1023 number |
| SEQ TRIG MODE | 87 | 0 step, 1 one, 2 mom, 3 togg | Trig | same numbers |
| SEQ GLIDE | 89 | 0-127 = 0-7 | Glide | the screen shows 0-7 |
| SEQ SPACING | 90 | 0-127 = 0-24 | Space | the screen shows 0-24 |
| EXP PEDAL | 100 | 0-127 (heel to toe) | not implemented | see README |
| BYPASS | 102 | 0-64 bypass, 65-127 engage | Engage | a switch |
| (no CC) | | | Pattern | the pedal loads a pattern into the four steps; we keep Pattern as its own choice (--- = your four steps) |
| (ours) | | | Sync | tempo sync of the sequencer; the pedal has none |

Off-by-ones: Mode is counted 0-5 here (the pedal's CC 59 starts at 0 for mode 1 too). Glide, Space and Rate show the pedal's
own numbers on screen but are stored 0..127 like the CC.
