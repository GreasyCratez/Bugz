# Bugz

![Bugz](docs/screenshots/bugz.png)

A six-mode glitch and mangling effect with a mini-sequencer, for Akai MPC standalones. Modelled on the Syntax Error 2
pedal by Alexander Pedals (a GreasyCratez recreation: our own code, no brand, logo, text or artwork of the original anywhere in
the plugin). STRETCH replays a buffer with feedback, AIR is a grainy lo-fi reverb, RING a ring modulator with random dial
tones, CUBE cubic fuzz with a resonant filter, FREQ a frequency shifter with delay feedback and WAVE a chorus / flanger / FM
modulator. Every mode runs through a sample crusher, a pitch shifter and a tone control, and a four-step sequencer can drive
any knob. It adds MPC tempo sync for the sequencer and a BENT page of circuit bends.

- uid `Bugz`, version 0.2.1, effect (stereo in / stereo out), BENT rev GC-46 (turquoise board, a beetle in the copper).
- Needs MPC OS 3.10.1 or later with External Plugin Support on. On the MPC Sample it runs as Knob FX (see below).

## Controls

The pedal (a 3D render on the left of the screen) is the real one's layout: four knobs across the top (A B X Y), MODE at the left, MIX at the right,
a small display, the CONTROL and BYPASS footswitches. Three tabs show the pedal's three pages.

| Page | A / B / X / Y | Also |
|---|---|---|
| PEDAL (MAIN) | A = SAMP, then the mode's three: STRETCH PLAY SIZE FEED, AIR SIZE SOFT PDLY, RING FREQ RAND DPTH, CUBE DRIV FILT RESO, FREQ SHFT FEED DLAY, WAVE RATE DPTH FEED | MODE, MIX; a mode pick-list on the outboard panel |
| ALT | PITCH, P.MIX, VOL (parameter 0), TONE | same MODE, MIX, footswitches |
| SEQ | STEP A, B, C, D | RATE and GLIDE where MODE and MIX sit; outboard: SPACE, TARGET, PATTERN, SYNC MPC, the four TRIG buttons |
| BENT | Rot, Stick, Leak, Skew, Fuse, Fold, Gen, BEND | |

- **SAMP** sample crusher: bit depth 16 to 4 and sample rate 48 kHz down to 2 kHz as it goes up; off at 0.
- **STRETCH** PLAY is speed and direction (0 % forward, 50 % stopped, 100 % reverse, slowing and pitching down in between),
  SIZE is the buffer window 25 ms to 1.2 s, FEED feeds the output back into the buffer.
- **AIR** SIZE the decay (0.25 to 8 s), SOFT the diffusion, PDLY the pre-delay (0 to 250 ms).
- **RING** FREQ the carrier (5 Hz to 5 kHz), RAND the rate of random carrier jumps, DPTH how far (up to 4 octaves).
- **CUBE** DRIV the drive (high settings add an octave), FILT / RESO a resonant low-pass; RESO at minimum bypasses it.
- **FREQ** SHFT +-1.5 kHz (small near the centre), FEED feedback, DLAY 1 to 450 ms after the shift.
- **WAVE** RATE 0.05 Hz up to 1.5 kHz (audio-rate FM), DPTH the swing, FEED feedback (more = flanger, less = chorus).
- **PITCH** -12 to +12 semitones; **P.MIX** dry to shifted (off at 0 semitones); **TONE** flat in the middle; **VOL** unity at 50 %.
- **Sequencer** four steps drive the knob chosen by TARGET (Samp, Param 1-3, Pitch, P.Mix, Vol, Tone, Mix, Off) while it runs.
  RATE (0-1023 on screen), GLIDE (0 = long glide ... 7 = none), SPACE (0 = very choppy ... 24 = no muting), TRIG: STEP (each
  tap of the CONTROL key = next step), ONE (runs once), MOM (runs while the key is latched), TOGG (on = run, off = stop).
  PATTERN: --- uses your four steps, 1 to 8 are built-in. SYNC MPC: RATE steps 2 bars, 1 bar, 1/2, 1/4, 1/8, 1/16, 1/32 of the MPC tempo.
- **CONTROL** key = the pedal's CONTROL switch (runs the sequencer). **BYPASS** key = engage / bypass (true dry when off).

## Pages and Q-Links (MPC Key 61)

Function keys: **PEDAL**, **ALT**, **SEQ**, **BENT**. Q-Links are `Column` banks of four, read top to bottom. On the deck bank 1 is the left column (top Q-Link = A = the leftmost knob on the pedal).

| Bank (Q-Links) | PEDAL | ALT | SEQ |
|---|---|---|---|
| 1 (13 / 9 / 5 / 1) | A Samp, B, X, Y | Pitch, P.Mix, Volume, Tone | Step A, B, C, D |
| 2 (14 / 10 / 6 / 2) | Mode, Mix, Run, Engage | same | Rate, Glide, Run, Engage |
| 3 (15 / 11 / 7 / 3) | | | Space, Target, Pattern, Sync |


BENT: two columns, 13 / 9 / 5 / 1 = Rot, Stick, Leak, Skew; 14 / 10 / 6 / 2 = Fuse, Fold, Gen, BEND.

## BENT (REV GC-46)

All inert while BEND is down (bit-identical to stock, tested in every mode). Rot: a stray bit flips in the sample memory.
Stick: a stuck buffer, now and then a few ms loop on the spot. Leak: hiss on the wet signal. Skew: a drifting clock, a slow
random wobble on the wet signal. Fuse: the output fed back into the input. Fold: a wavefolder. Gen: the sequencer's firmware:
Stock, Shuffle (random step order), Drunk (a random walk over the steps).

## Programs (21)

Init, Rubber Tape, Reverse Echo, Lo-Fi Cave, Dust Room, Dial Tone, Robot Choir, Cube Fuzz, Octave Stab, Spiral Echo, Phase
Shift, Bug Chorus, Flange Crawl, Warble FM, Pitch Bug, Arcade Steps and Gated Mud (these two run the sequencer), and four
"Bent:" programs (Bit Rot, Stuck Buffer, Fuse, Folded).

## MPC Sample (Knob FX)

shortName `BUGZ`. On the MPC Sample there is no screen: these six are the whole pedal; everything else stays at program 0's value.

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Mode (Stretch / Air / Ring / Cube / Freq / Wave) | X (the mode's second control) |
| 2 | B (the mode's first control; PLAY in STRETCH) | Y (the mode's third control) |
| 3 | Mix | Samp (the crusher) |

Program 0 on the MPC Sample: engaged, STRETCH at a gentle PLAY 24 % / SIZE 47 % / FEED 31 %, Mix 50 %, sequencer off, Pitch 0 and
P.Mix off, Tone flat, Sync off. Nothing waits for a footswitch. The value text under each knob follows the chosen mode.

## How it works, and what is measured

See `docs/DESIGN.md` (sources, every "our reading, the manual gives no number") and `docs/CC-MAP.md` (the pedal's MIDI
chart; knob values are its CC values). Measured offline by `tests/dsp_test.cpp` (48 kHz):
- SAMP: 13.3 / 9.4 / 4.9 bits and 17.0 / 5.1 / 2.0 kHz at 40 / 80 / 120 (counted distinct levels and hold lengths).
- STRETCH: the 1x echo is half the window (42.3 ms at SIZE 40); PLAY 25 % plays a 1 kHz tone at 605 Hz (606 target), PLAY 50 % at
  211 Hz; PLAY 100 % plays a rising saw backwards.
- AIR: RT60 0.49 / 1.19 / 3.21 s at SIZE 32 / 64 / 100 (dial 0.60 / 1.43 / 3.83: the in-loop damping shortens it); first reflection
  exactly pre-delay + 11 ms.
- RING: 296 Hz carrier on 1 kHz gives sum and difference tones equal (-9.1 dB), input and carrier at -147 dB.
- CUBE: odd harmonics only at moderate drive (H3 -33 dB, H2 below -160 dB), H2 at DRIV 120 rises 30 dB; the filter rolls off 24 dB
  between 0.2x and 4x the cutoff, and RESO 0 is flat.
- FREQ: +201 Hz shift on 1 kHz: wanted sideband -6.0 dB, mirror -55 dB; negative shifts mirror it.
- WAVE: 2.89 Hz, 5.0 ms swing: +150 / -165 cents, formula 150; measured rate 2.80 Hz.
- PITCH: -12, -5, +1, +7, +12 semitones within 0.1 cent.
- Sequencer: 1/8 synced at 120 BPM = 0.2500 s per step; free RATE 60 = 2.13 steps/s (0.468 s per level change, 0.469 wanted); SPACE 0
  mutes 60 % of the time at SPACE 0 (against far less at 24); ONE returns to the normal level after four steps; MOM stops on release.
- MIX 0 and bypass are bit-exact dry; Bend Off is bit-identical with every bend at 70 % in all six modes; Init sits at -0.35 dB
  against bypass on a plucked saw; every program renders finite, under full scale and not silent; six 25 s random-parameter
  stress runs (all modes, bends, sequencer, sync) stay finite and bounded; output independent of the host's block size.

## CPU and memory

PC figure (the MPC is slower and has not been measured): 0.23 to 0.43 % of one core depending on the mode (AIR the highest),
with the crusher and pitch shifter on. Memory about 1.1 MB per instance (a 131072-sample stretch buffer, a 65536-sample freq
delay, small reverb and shifter buffers), allocated once in the constructor. Nothing is allocated, locked, logged or read from
disk in `process()`; no threads.

## Not implemented / our reading

- No MIDI (effects get none), no expression-pedal morph, no 32-preset bank or preset naming (the MPC's programs are the
  presets), no configuration menu. The stereo modes of the pedal's jacks are not modelled; Bugz sums to mono for the effect
  and keeps the stereo dry (AIR and WAVE give a stereo wet).
- The manual gives few numbers: every range and curve above is our reading, listed in `docs/DESIGN.md`. The pedal's FXCore
  algorithms are not known; ours are standard ones (dual-tap windowed delay for the pitch shifter and STRETCH, a Freeverb-style
  reverb, a Hilbert-pair frequency shifter).
- RUN is a latching touch key (the real CONTROL switch is momentary or latching depending on TRIG).
- The newer Syntax Error XP (eight modes) is not modelled: no manual was found.

## Look

0.1.3 (skin only, 2026-12-10): bugs only. The record crates, loose records and the two stray pixel blocks are gone;
our own shaded beetles, ladybirds, ants and a fly crawl across the silver instead. Layout, Q-Links and controls are unchanged.

0.1.2 (skin only, 2026-12-09): toned down because the 0.1.1 face, true to the pedal, was hard on the eyes. Every print
colour is pulled towards grey and dimmed (dusty, vintage rainbow; an oxblood bottom band), the flake is a darker satin grey with
fewer glints, the display and value text are a softer white, and the scene has nine crates instead of sixteen and four free
bugs instead of fourteen. Layout, Q-Links and controls are unchanged.

0.1.1 (skin only): a metal-flake silver box with a lit bevel and four coloured jack nuts on its top edge; stepped rainbow
bands in a left and a right group; shaded, slatted, isometric tumbling record crates in the rainbow colours with our own
shaded beetles, ladybirds, ants and flies crawling on and out of them (never pixel sprites); four gloss-black fluted knobs with
glossy white pointers (A B X Y) under huge white-outlined letters, MODE and MIX at the sides; a black dot-matrix display that
follows the live mode; a red band with a fat white wordmark and its offset shadow, a thin hand tag line, two round chrome
hex-nut footswitches. Our "GREASYCRATEZ" mark sits where the maker's logo does. The outboard panel is a slimmer flake box
marked "OURS", its window the pedal's display blown up. No maker logo, name or artwork anywhere.

## Status

0.1.4 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged). Tested on the MPC Key 61 (MPC OS 3.10.1.12), 2026-12-10.

0.1.3: skin only (crates removed, bugs only); built and tested offline 2026-12-10 (build_all clean, host_sim 20/20); installed on the MPC Key 61 2026-12-10 (app restarted), not seen there yet.
0.1.2: skin only (calmer colours, fewer crates and bugs); built and tested offline 2026-12-09 (build_all clean, host_sim
20/20, desktop snapshot ok, Q-Links.json unchanged); installed on the MPC Key 61 2026-12-09, not seen there yet.
0.1.1: skin only; built and tested offline 2026-12-08; installed on the MPC Key 61 2026-12-08 (app restarted), not seen or heard there yet.
0.1.0 built and tested offline 2026-12-08 (DSP tests, validator 0 errors / 0 warnings, native + arm32 + arm64, host_sim PASS);
installed on the MPC Key 61 2026-12-08, not seen or heard there yet.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Changes

* **0.2.1** (2027-01-01, tested on the MPC Key 61): skin only. The PEDAL, ALT and SEQ pages lie on a butcher-block desk with wood showing all round: the pedal at 95 %, the control deck a sheet beside it (tools/desk_wood.py, tools/render_pedal.py --desk). BENT, sound, parameters and Q-Link order unchanged.
* **0.2.0** (2026-12-14, tested on the MPC Key 61 2026-12-17): fixes a crash in RING mode at high carrier settings (the sine table was read out of range). New 3D skin, built like Howlz and Junkz: the pedal is a path-traced, tilted perspective plate on the left (tools/render_pedal.py in Blender; live pointers on its six knobs, two LEDs, touch areas over its footswitches) and the Q-Link columns live on a control deck on the right (A B X Y; MODE MIX and the two footswitches; on SEQ also SPACE TARGET PATTERN SYNC and the TRIG keys). The live display and the MODE list moved onto the deck. The Greasy.wtf mark replaces the GREASY / CRATEZ lettering under the display. Skin only: sound, parameters and Q-Link order unchanged; the Q-Link frames now sit on the deck's columns. The build never calls Blender (tools/chassis/ holds the baked plates; tools/export_print.py, render_pedal.py, render3d.py and pack_chassis.py remake them).
* **0.1.5** (2026-12-12): Picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.4** (2026-12-10): first public release. Status LEDs glow when on and stay dark when off (skin only).

## Licence

MIT, Copyright (c) 2026 GreasyCratez. Fonts: Archivo Black, Silkscreen, Barlow Semi Condensed, Sedgwick Ave (SIL OFL, licences in `tools/fonts/`).
