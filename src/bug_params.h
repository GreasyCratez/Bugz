// bug_params.h - Bugz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// Every knob parameter is 0..127 like the pedal's own MIDI CCs (docs/CC-MAP.md): SAMP 50, PARAM1..3 51..53, PITCH 54,
// PITCH MIX 55, VOLUME 56, TONE 57, MIX 58, MODE SELECT 59 (0..7 -> our choice index), SEQ STEP A..D 80..83, SEQ ASSIGN
// 84, SEQ RUNNING 85, SEQ RATE 86, SEQ TRIG MODE 87, SEQ GLIDE 89, SEQ SPACING 90, BYPASS 102. The MPC gives effects
// no MIDI, so the numbers only matter to a player who knows the pedal's chart.

#pragma once

namespace bgp {

enum P
{
    kVolume,                                    // ALT page VOL (unity at 50 %). Parameter 0 is nudged by the host on load.
    // --- pedal face: MODE knob, then A B X Y (MAIN page), MIX -------------------------------------------------------------
    kMode,                                      // the MODE encoder: Stretch, Air, Ring, Cube, Freq, Wave
    kSamp, kParam1, kParam2, kParam3,           // A B X Y on the MAIN page: SAMP + the mode's three controls
    kMix,                                       // MIX / DATA knob
    // --- ALT page (press the MODE knob): the other four controls ------------------------------------------------------------
    kPitch, kPMix, kTone,                       // PITCH, P.MIX, TONE (VOL is parameter 0)
    // --- footswitches ---------------------------------------------------------------------------------------------------
    kEngage,                                    // BYPASS / PRESET switch: tap = bypass or engage
    kRun,                                       // CONTROL switch: runs the sequencer (how, depends on Trig)
    // --- SEQ page: the mini-sequencer ---------------------------------------------------------------------------------------
    kStepA, kStepB, kStepC, kStepD, kSeqRate, kGlide, kSpace, kTrig, kTarget, kPattern,
    // --- ours -------------------------------------------------------------------------------------------------------------
    kSync,                                      // sequencer RATE steps note divisions of the MPC tempo
    // --- BENT page: circuit bends on the board, all inert while Bend is down ------------------------------------------------
    kBRot, kBStick, kBLeak, kBSkew, kBFuse, kBFold, kBGen, kBend,
    kNumParams
};

}  // namespace bgp
