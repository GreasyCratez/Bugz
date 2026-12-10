# Bugz: design notes

Modelled on the **Alexander Pedals Syntax Error 2** ("enhanced audio computer system", Venture Series, manual v1.01,
December 2021). Which version: the user wrote "Syntax Error 2", and the maker's manual and the retailer pages on
2026-12-08 list the 2 as the current standard model; a newer **Syntax Error XP** (eight modes, a three-page OLED menu) was
announced for 2026, but its manual could not be found, so it is not modelled. If an XP manual turns up, the two extra
modes are new `Mode` choices appended at the end.
Our own code, numbers and behaviour only: no text, artwork or code of the original.

## Sources (read 2026-12-08)

- Manual PDF (`Syntax Error 2 Manual Web 101.pdf` from the maker's site; text copy `briefs/Bugz-ref/se2.txt`, reference only,
  never shipped): controls and display, presets, expression pedal, SOUND MODES, MINI-SEQUENCER, GLOBAL CONFIGURATION,
  STEREO MODES, MIDI implementation, specifications.
- Retailer product photos (front `briefs/Bugz-ref/photo_front.jpg`, jack end `photo_1.jpg`), reference only.

## What the pedal is (from the manual)

An FXCore DSP pedal with six sound modes, four knobs A B X Y (MAIN page, and ALT page via a press of the MODE encoder), a
MIX / DATA knob, the MODE encoder, an OLED, two footswitches (CONTROL, BYPASS / PRESET), a MultiJack (expression, remote
footswitch or MIDI), USB MIDI, 32 presets (8 reachable by foot), a 4-step mini-sequencer.
- MAIN page: A = SAMP (sample crusher: reduces bit depth and sample rate at higher settings), B / X / Y = the mode's three.
- ALT page: PITCH (-1..+1 octave in semitones), P.MIX (dry to fully shifted), VOL (unity at 50 %), TONE (brightness).
- Modes (the manual's words, our readings in brackets):
  - STRETCH records the input into a buffer and plays it back live. PLAY = speed and direction, "forward at 0 % and
    reverse at 100 %, middle settings slow down and pitch down" [speed = 1 - 2 x PLAY: 0 % = 1x forward, 50 % = stopped,
    100 % = 1x backwards]. SIZE = buffer size, shorter = choppy [25 ms to 1.2 s]. FEED = feedback into the buffer.
  - AIR "grainy, lo-fi reverb like very early digital and analogue reverberation, early reflections and slow build times".
    SIZE = decay time and chamber size, SOFT = diffusion, PDLY = pre-delay [a lo-passed input, 4 allpass diffusers, 8
    damped combs in two banks, six early taps; RT60 0.25-8 s dial, measured 0.5/1.2/3.2 s at 32/64/100; pre-delay 0-250 ms].
  - RING "balanced ring modulation". FREQ = carrier (added and subtracted) [5 Hz-5 kHz]. RAND = a random carrier frequency
    for "sample and hold" dial tones [RAND = the S&H rate, 0 = off, up to 40 Hz], DPTH = the range of the RAND modulation
    [up to 4 octaves].
  - CUBE "math-based cubic distortion and fuzz, with a tunable resonant filter". DRIV = drive, "higher settings also add
    some octave fuzz" [x - x^3/3 soft limiter; above half drive a squared term is added, DC-blocked]. FILT = cutoff
    [100 Hz-12 kHz low-pass], RESO "set to minimum to bypass the filter" [done].
  - FREQ "frequency shift ... all of the intervals are broken". SHFT = shift, "smallest shifts are in the center of the
    range" [+-1.5 kHz, cubic taper, 0 at the centre; a 12-pole Hilbert pair, measured 55 dB sideband rejection].
    FEED = feedback, DLAY = delay after the shift: "minimum = phaser-like, maximum = spiral echo" [1 ms-450 ms, feedback
    through the shifter].
  - WAVE "time based modulator: chorus, vibrato, flanger, FM". RATE "from very slow up to the audible band" [0.05 Hz-1.5 kHz],
    DPTH "we let you modulate it all the way", FEED "higher = flange, lower = chorus" [centre delay 10 ms at FEED 0 down to
    1.5 ms at FEED 127, feedback up to 85 %; left and right a quarter cycle apart].
- Sequencer: steps A-D on the four knobs, RATE, GLIDE ("at very low settings the sequencer will glide for a long time and
  may not reach the final values" [GLIDE 0 = slew time 8 steps long ... 7 = none]), SPACE ("muting or staccato between
  steps, at low settings very choppy, at high no muting" [0 = the last half of each step muted ... 24 = none, applied to the
  whole output]), TRIG (STEP: each tap = next step; ONE: run once then normal; MOM: runs while held; TOGG: tap to start, tap
  to stop, state saved with the preset), SEQ-> (which knob; "all knobs are available" [ten values: the nine knobs and Off]),
  PATT (eight built-in patterns, or your own) [our eight are our own shapes].
- Stereo: the pedal is mono / sum / stereo-in and processes "the sum of left and right, split to both outputs in most
  modes; some modes process the stereo image separately". Bugz sums to mono for the effect and keeps the stereo dry; AIR and WAVE
  make a stereo wet.
- The chain order inside the DSP (crusher / mode / pitch / tone) is not in the manual: [ours: SAMP first, then the mode,
  then PITCH, then MIX, TONE and VOL].
- Not implemented: the expression-pedal morph (heel and toe snapshots of every knob; the MPC has Q-Links and
  automation instead), the 32 internal presets and their naming (the MPC's program list is the preset mechanism; we ship 21
  programs), the MultiJack / MIDI / display configuration menu, the PRESET footswitch hold.

## Which of ours are not on the real pedal

SYNC (the sequencer's RATE steps the MPC tempo: 2 bars to 1/32), the direct mode pick-list, the whole BENT page, Pattern as
a separate parameter (the pedal loads a pattern into the steps), and everything on the outboard panel.

## Parameter order

0 Volume (the ALT page VOL), 1 Mode, 2-5 A / B / X / Y, 6 Mix, 7 Pitch, 8 P.Mix, 9 Tone, 10 Engage, 11 Run, 12-15 Step A-D,
16 Rate, 17 Glide, 18 Space, 19 Trig, 20 Target, 21 Pattern, 22 Sync, 23-30 BENT (Rot, Stick, Leak, Skew, Fuse, Fold, Gen, Bend).

## Pages and Q-Links (MPC Key 61)

PEDAL / ALT / SEQ are the same pedal face; BENT is the mod board. The real face is landscape, so its A B X Y knobs are a
ROW, not a column: Q-Links stay `"Bank Direction": "Column"` and bank 1 = A, B, X, Y (13 / 9 / 5 / 1; the frame encloses the top
row, top knob = A = leftmost on screen), bank 2 = MODE, MIX, CONTROL footswitch, BYPASS footswitch (13+1 / ...: Q-Links 14 / 10 / 6 / 2),
bank 3 (SEQ only, the outboard column, vertical) = SPACE, TARGET, PATTERN, SYNC. ALT: bank 1 = PITCH, P.MIX, VOL, TONE.
This is the one place we kept the real pedal's shape over the vertical-strip rule: an upright re-layout of a landscape box
would not look like the pedal. If it is awkward on the Key 61, the fix is to reskin the face upright (decision for the user).

## The real panel: photo versus ours (`briefs/Bugz-ref/photo_front.jpg`)

Written before drawing, ticked off after:
1. Box: landscape 1.28 : 1, silver sparkle finish, small corners. Ours the same size and ratio; sparkle = fine bright and dark flecks. done
2. Art: horizontal rainbow bands (red, orange, yellow, green, blue), a left group and a right group with the silver showing
   in the middle, covered with their illustration of tumbling coloured cubes. Ours: the same bands in the same arrangement; our
   own scatter of pixel-art bugs (beetle, ladybug, ant, moth) in place of the cubes. No cube, no copy of their art. done
3. Knobs: black, fluted (scalloped edge), glossy, a white pointer line; four across the top, MODE bottom left (a bit larger
   fluted encoder), MIX right. Ours: fluted black knobs with a white line, same positions. done
4. Labels: A B X Y and MODE / MIX in a heavy black sans with a white outline. Ours: Archivo Black (OFL), same outline. done
   Real MODE has "PRESS PAGE / HOLD MENU" under it: ours has none (the pages are tabs).
5. Display: a black OLED with white pixel text, four control names with value bars across the top, a big word in the middle,
   mode name + page + MIX at the bottom. Ours: the same layout, a pixel font (Silkscreen, OFL); on PEDAL its text follows the live mode. done
6. Logo above the display on the real one -> ours "GREASYCRATEZ" with a small beetle. done
7. Two small yellow-green LEDs above the footswitches. Ours the same (Run left, Engage right). done
8. Red band across the bottom with a thin spectrum line, the big white wordmark in two lines + "enhanced audio computer
   system" and the footswitch labels "control" and "bypass / preset". Ours: a red band, spectrum line, BUGZ in one line (two
   lines do not fit a 3-row band at this size), our tagline, "control" and "bypass". done
9. Footswitches: chrome with a hex nut, left and right. Ours: the family's chrome 3PDT. done
10. Jacks on the top edge (red, white, blue, black). Ours drawn at the top edge in the same colours. done
Could not match: the exact silver (a real sparkle is a photograph), the exact wordmark typeface and the superscript 2,
the cubes (by rule), and the real knobs' translucent highlights.

## Interpretation calls

- Init = Stretch, PLAY 24 %, SIZE 47 %, FEED 31 %, MIX 50 %, engaged, sequencer off: audible, no footswitch needed; -0.35 dB
  against bypass on a plucked saw.
- RUN is a latching touch key. TRIG MOM keeps running while the key is latched on (a touch screen has no hold).
- Sequencer step values replace the target knob while it runs and the glide slews between them; with the sequencer off the
  knob is untouched.
- Equal-power MIX: the manual says only "wet / dry mix"; the family's level-match rule made equal power the right choice.

## Reskin 2026-12-08

Skin-only pass (0.1.1): "as close as possible to the real face, with a GreasyCratez spin". Studied
`briefs/Bugz-ref/photo_front.jpg` (cropped and zoomed into every part), `photo_3.jpg` (three-quarter view: knob and
footswitch heights) and `photo_1.jpg` (jack end).

### Part by part: the real pedal, and ours in 0.1.0

| Part | Real pedal (photo) | Ours in 0.1.0 |
|---|---|---|
| Enclosure | Landscape die-cast box, 1.29 : 1, **silver metal-flake**: a bright (230, 230, 235) base with a coarse sparkle (pixel spread about 19 levels), rounded corners, a bare silver margin of about 1 % round the print, a lit top-left edge. | Right ratio; a flat grey gradient with faint noise (spread 3), no bevel, no margin. |
| Jacks | Four on the top edge: red, white, blue, black **hex nuts seen from the side** with a black sleeve on top, about 15 % of the box width each. | Four flat coloured tabs 17 px tall, cut by the screen edge. |
| Rainbow | Red, orange, yellow, green, blue. Not horizontal: **one fan of rays** meeting far off to the right (measured: about 2.9 box widths right of the left edge, at the top edge), so the bands rise to the right, more steeply lower down. A left group and a right group with **stepped vertical ends** ("big pixels") and bare silver between; one small detached red block at the top. Flat, opaque ink. | Level bands of equal height, ends roughly right. |
| Tumbling art | About 18 **cubes** in the five colours, each shaded in three flat tones (light = colour mixed 40 % to white, mid, dark = 2/3), every one at its own angle, 4 to 13 % of the box width; a few small muted "far" cubes. Knobs and labels sit on top of them. | 13 flat pixel-sprite bugs standing upright in the gaps. No solids, no depth. |
| Knobs | Six identical: **gloss black, nine-lobed fluted body**, rounded shoulder, almost flat top, a **thick white pointer bar** from near the centre to the rim; hard window glints on the lit flanks; a soft shadow on the face. About 10.5 % of the box width. | Fluted outline, but a flat gradient disc with a drawn circle "dome" and a thin line. |
| Letters | A B X Y: a geometric extra-bold capital about 32 px high at our scale, black with a **white mitred outline**, printed straight on the art. MODE / MIX: a wide heavy sans, same outline; small heavy lines under them. | Archivo Black 34 px with a round-cornered outline; a white pill under every label for the value. |
| Maker's mark | Above the display: a heavy condensed word over a thin, very wide second word, black on a white outline. | "GREASYCRATEZ" in one line with a small beetle and an underline. |
| Display | A black OLED window (27 % of the width), **thin 5 x 7 dot-matrix letters**: four control names with a block-and-line value bar each, a double-size name, mode + page and a MIX bar. | Right content, in a fat pixel font (Silkscreen Bold) 6 px high. |
| LEDs | Two small pale yellow-green domes straight in the face (no bezel), above the footswitches. | Dark chrome-bezel LEDs. |
| Rainbow rule | A thin **smooth spectrum gradient** line over the red band (green, yellow, orange, red, violet, blue, teal, green, yellow). | Five hard colour segments. |
| Red band | The bottom fifth, (175, 52, 56), the print's rounded bottom corners. | Right. |
| Wordmark | Two lines of a **fat geometric white capital** (Avant-Garde-like) with a small superscript; a thin, wide-tracked monoline lower-case tag line under it; "control" left, "bypass" over a rule over "preset" right, in the same thin letter. | "BUGZ" in Archivo Black (a grotesque, not geometric), tag line in Barlow. |
| Footswitches | Chrome: a **hex nut** (corners left and right) on a round dress washer, a threaded bushing, a round cap with a flat brushed top; the nut is 13 % of the box width. | A dark ring, a grey gradient disc and a cap: no nut, no chrome. |
| Proportions | Knobs A B X Y at 10 / 36 / 63 / 90 % across, 12.5 % down; MODE and MIX at 49 % down; display 43 to 60 % down; LEDs 73.5 %; band from 78 %. | Within a few percent. |

### The plan for 0.1.1

- Box: metal-flake generator (two noise scales, bright glints, dark pits, a faint colour scatter), a lit bevel from a
  height map, a drop shadow, room above the box for real jack nuts (the box becomes 752 x 580, same ratio).
- Print layer drawn at 3x: the fan of bands (our own step positions), **tumbling record crates** in place of the cubes
  (a small 3D routine: slatted sides, open top, records and sleeves standing in them, three flat tones per crate chosen
  by one light), **our bugs** as shaded insects (beetle, ladybird, ant, fly; body, legs, antennae, wings: never pixel
  sprites) crawling on the crates' faces (drawn in the face's own plane), out of them, and across the silver.
- Knobs, footswitches and LEDs from lit height maps; the knob re-lit on every frame so the flutes turn and the
  highlights stay put.
- Letters: Montserrat 900 for A B X Y and Montserrat 800 for the wordmark (OFL, geometric), Archivo Black for MODE / MIX,
  Jura for the thin lines, all with a mitred white outline where the real print has one. Values in small black display
  slots (the pedal's own OLED, repeated small) instead of white pills.
- Display: our own 5 x 7 dot-matrix letters, doubled so the control names stay readable on the MPC (the window is a
  little wider than the real one for that).
- Outboard panel: a second, slimmer flake box with a red header band; its content is the pedal's display blown up (a
  black window with the same dot-matrix letters; the mode list is a menu with the lit row inverted).

### Result (0.1.1) and what still differs

Built and looked at over several rounds against `photo_front.jpg`. Round fixes: jacks redrawn (black sleeve with the socket
mouth, a lifted black nut so it shows on the dark page); crates and ants moved off the GREASYCRATEZ mark and the B value slot.
Still differs: the real flake is a photograph (ours is generated noise); the real wordmark is two lines in an Avant-Garde-like
face (ours is one line in Montserrat 800, as three rows do not fit); the real art has about 18 plain cubes, ours has fewer but
detailed crates with bugs; no "PRESS PAGE / HOLD MENU" legend (pages are tabs); our value slots are black displays where the
real face has none (the MPC draws live values). No control moved; Q-Link banks unchanged.
