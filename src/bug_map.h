// bug_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "bug_engine.h"
#include "bug_params.h"

#include <cmath>
#include <initializer_list>

namespace bgp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                        // Volume: unity (the pedal's 50 %)
    0,                         // Mode: Stretch
    0, 30, 60, 40,             // Samp, Param 1 (Play), Param 2 (Size), Param 3 (Feed)
    64,                        // Mix
    64, 0, 64,                 // Pitch (0 st), P.Mix (off), Tone (flat)
    1, 0,                      // Engage on, Run off
    0, 43, 85, 127,            // Step A..D
    60, 55, 127, 3, 9, 0,      // Rate, Glide, Space (24 = no muting), Trig (Togg), Target (Off), Pattern (---)
    0,                         // Sync off
    0, 0, 0, 0, 0, 0, 0, 0,    // BENT
};

inline bgz::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    bgz::Settings s;
    s.vol = v[kVolume]; s.mode = std::clamp(i(kMode), 0, bgz::kNumModes - 1);
    s.samp = v[kSamp]; s.p1 = v[kParam1]; s.p2 = v[kParam2]; s.p3 = v[kParam3];
    s.mix = v[kMix]; s.pitch = v[kPitch]; s.pmix = v[kPMix]; s.tone = v[kTone];
    s.engage = b(kEngage); s.run = b(kRun);
    s.step[0] = v[kStepA]; s.step[1] = v[kStepB]; s.step[2] = v[kStepC]; s.step[3] = v[kStepD];
    s.rate = v[kSeqRate]; s.glide = v[kGlide]; s.space = v[kSpace];
    s.trig = std::clamp(i(kTrig), 0, 3); s.target = std::clamp(i(kTarget), 0, bgz::kNumTarget - 1);
    s.pattern = std::clamp(i(kPattern), 0, 8);
    s.sync = b(kSync);
    s.bend = b(kBend);
    s.bRot = v[kBRot]; s.bStick = v[kBStick]; s.bLeak = v[kBLeak]; s.bSkew = v[kBSkew]; s.bFuse = v[kBFuse]; s.bFold = v[kBFold];
    s.bGen = std::clamp(i(kBGen), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different mode or part of the pedal. The last four carry bends.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Rubber Tape", { { kMode, 0 }, { kParam1, 45 }, { kParam2, 70 }, { kParam3, 70 }, { kMix, 70 } } },
        { "Reverse Echo", { { kMode, 0 }, { kParam1, 127 }, { kParam2, 80 }, { kParam3, 60 }, { kMix, 80 } } },
        { "Lo-Fi Cave", { { kMode, 1 }, { kSamp, 50 }, { kParam1, 100 }, { kParam2, 90 }, { kParam3, 40 }, { kMix, 70 }, { kVolume, 42 } } },
        { "Dust Room", { { kMode, 1 }, { kParam1, 60 }, { kParam2, 40 }, { kParam3, 10 }, { kMix, 55 }, { kTone, 50 } } },
        { "Dial Tone", { { kMode, 2 }, { kParam1, 70 }, { kParam2, 70 }, { kParam3, 60 }, { kMix, 90 } } },
        { "Robot Choir", { { kMode, 2 }, { kParam1, 40 }, { kParam2, 0 }, { kParam3, 0 }, { kMix, 80 } } },
        { "Cube Fuzz", { { kMode, 3 }, { kParam1, 90 }, { kParam2, 80 }, { kParam3, 50 }, { kMix, 100 }, { kVolume, 64 } } },
        { "Octave Stab", { { kMode, 3 }, { kParam1, 120 }, { kParam2, 90 }, { kParam3, 0 }, { kMix, 100 }, { kVolume, 64 } } },
        { "Spiral Echo", { { kMode, 4 }, { kParam1, 80 }, { kParam2, 100 }, { kParam3, 100 }, { kMix, 70 } } },
        { "Phase Shift", { { kMode, 4 }, { kParam1, 70 }, { kParam2, 50 }, { kParam3, 0 }, { kMix, 60 } } },
        { "Bug Chorus", { { kMode, 5 }, { kParam1, 30 }, { kParam2, 40 }, { kParam3, 20 }, { kMix, 64 } } },
        { "Flange Crawl", { { kMode, 5 }, { kParam1, 20 }, { kParam2, 70 }, { kParam3, 110 }, { kMix, 80 }, { kVolume, 52 } } },
        { "Warble FM", { { kMode, 5 }, { kParam1, 100 }, { kParam2, 80 }, { kParam3, 0 }, { kMix, 90 } } },
        { "Pitch Bug", { { kMode, 5 }, { kParam1, 20 }, { kParam2, 30 }, { kParam3, 20 }, { kPitch, 76 }, { kPMix, 100 }, { kMix, 90 } } },
        { "Arcade Steps", { { kMode, 4 }, { kParam1, 60 }, { kParam2, 80 }, { kParam3, 40 }, { kMix, 80 }, { kTarget, 4 }, { kPitch, 64 }, { kPMix, 127 },
                            { kPattern, 1 }, { kSeqRate, 70 }, { kGlide, 127 }, { kRun, 1 }, { kTrig, 3 } } },
        { "Gated Mud", { { kMode, 1 }, { kParam1, 90 }, { kParam2, 80 }, { kParam3, 10 }, { kMix, 90 }, { kTarget, 8 }, { kPattern, 3 }, { kSeqRate, 60 },
                         { kSpace, 40 }, { kGlide, 80 }, { kRun, 1 }, { kVolume, 50 } } },
        { "Bent: Bit Rot", { { kBend, 1 }, { kBRot, 95 }, { kSamp, 40 }, { kMode, 5 }, { kParam1, 40 }, { kParam2, 50 }, { kMix, 80 } } },
        { "Bent: Stuck Buffer", { { kBend, 1 }, { kBStick, 100 }, { kMode, 0 }, { kParam1, 30 }, { kParam2, 60 }, { kMix, 80 } } },
        { "Bent: Fuse", { { kBend, 1 }, { kBFuse, 55 }, { kBLeak, 40 }, { kMode, 1 }, { kParam1, 70 }, { kMix, 60 }, { kVolume, 50 } } },
        { "Bent: Folded", { { kBend, 1 }, { kBFold, 80 }, { kBSkew, 60 }, { kMode, 2 }, { kParam1, 55 }, { kMix, 80 }, { kVolume, 46 } } },
    };
    return p;
}

}  // namespace bgp
