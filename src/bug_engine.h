// bug_engine.h - Bugz DSP: a six-mode glitch / mangling processor with a sample crusher, a pitch shifter, a tone
// control and a 4-step mini-sequencer, modelled on the Syntax Error 2 pedal's manual (see docs/DESIGN.md).
//
// SPDX-License-Identifier: MIT
//
// Signal flow:
//   in L+R -> mono sum -> [BENT fuse: output fed back] -> SAMP sample crusher (bit depth + sample rate)
//      -> the MODE (Stretch / Air / Ring / Cube / Freq / Wave; Air and Wave make a stereo wet, the rest are mono)
//      -> [BENT: rot / stick / leak / skew / fold on the wet signal]
//      -> PITCH shifter (two windowed taps per side, +-12 semitones) blended in by P.MIX
//      -> MIX (equal-power wet / dry against the stereo dry) -> TONE (tilt) -> sequencer gate (SPACE)
//      -> VOL -> footswitch (crossfaded true bypass)
// The sequencer overwrites ONE knob (SEQ->) with its glided step value while it runs.
//
// Realtime: nothing is allocated in process(); every buffer is sized once in the constructor. Control work runs
// every kBlk = 16 samples; the inner loops use tables and one-pole filters, no transcendentals.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace bgz {

constexpr float kPi = 3.14159265358979f;
constexpr int kBlk = 16;

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
inline float volGain(float v) { v = clamp127(v); return v <= 64.0f ? std::pow(v / 64.0f, 1.6f) : 1.0f + (v - 64.0f) / 63.0f; }

// ---- parameter maps (shared by the plugin's value text and the tests) ---------------------------------------------------
constexpr int kNumModes = 6;
inline const char* modeName(int m) { static const char* n[kNumModes] = { "Stretch", "Air", "Ring", "Cube", "Freq", "Wave" }; return n[std::clamp(m, 0, kNumModes - 1)]; }
// The three mode controls (B, X, Y) per mode, as the pedal's display names them.
inline const char* modeCtl(int m, int k)
{
    static const char* n[kNumModes][3] = { { "PLAY", "SIZE", "FEED" }, { "SIZE", "SOFT", "PDLY" }, { "FREQ", "RAND", "DPTH" },
                                           { "DRIV", "FILT", "RESO" }, { "SHFT", "FEED", "DLAY" }, { "RATE", "DPTH", "FEED" } };
    return n[std::clamp(m, 0, kNumModes - 1)][std::clamp(k, 0, 2)];
}
inline float u01(float v) { return clamp127(v) / 127.0f; }
inline float sampBits(float v) { const float x = u01(v); return 16.0f - 12.0f * std::pow(x, 1.3f); }        // 16 .. 4 bit
inline float sampHold(float v) { const float x = u01(v); return 1.0f + 23.0f * std::pow(x, 2.2f); }        // 1 .. 24 samples
inline int pitchSemis(float v) { return (int)std::lround(u01(v) * 24.0f - 12.0f); }
inline float stretchSpeed(float v) { return 1.0f - 2.0f * u01(v); }                                         // +1 fwd .. 0 .. -1 rev
inline float stretchMs(float v) { return 25.0f * std::pow(48.0f, u01(v)); }                                 // 25 .. 1200 ms (window)
inline float airDecaySec(float v) { return 0.25f * std::pow(32.0f, u01(v)); }                               // 0.25 .. 8 s
inline float airPdlyMs(float v) { const float x = u01(v); return 250.0f * x * x; }
inline float ringHz(float v) { return 5.0f * std::pow(1000.0f, u01(v)); }                                   // 5 Hz .. 5 kHz
inline float ringRandHz(float v) { return u01(v) <= 0.0f ? 0.0f : 0.5f * std::pow(80.0f, u01(v)); }          // S&H rate 0 = off
inline float ringRandOct(float v) { return 4.0f * u01(v); }
inline float cubeDrive(float v) { const float x = u01(v); return 1.0f + 39.0f * x * x; }
inline float cubeHz(float v) { return 100.0f * std::pow(120.0f, u01(v)); }                                  // 100 Hz .. 12 kHz
inline float cubeQ(float v) { const float x = u01(v); return 0.6f + 9.0f * x * x; }
inline float freqShiftHz(float v) { const float u = (clamp127(v) - 63.5f) / 63.5f; return 1500.0f * u * u * u; }
inline float freqDelayMs(float v) { const float x = u01(v); return 1.0f + 450.0f * x * x; }
inline float waveHz(float v) { return 0.05f * std::pow(30000.0f, u01(v)); }                                 // 0.05 Hz .. 1.5 kHz
inline float seqHz(float v) { return 0.2f * std::pow(150.0f, u01(v)); }                                     // free: steps per second
constexpr int kNumDiv = 7;
constexpr float kDivBeats[kNumDiv] = { 8.0f, 4.0f, 2.0f, 1.0f, 0.5f, 0.25f, 0.125f };   // slow .. fast
inline const char* divName(int i) { static const char* n[kNumDiv] = { "2 bars", "1 bar", "1/2", "1/4", "1/8", "1/16", "1/32" }; return n[i]; }
inline int divIndex(float v) { return std::min(kNumDiv - 1, (int)(u01(v) * kNumDiv)); }
constexpr float kGlideK[8] = { 8.0f, 4.0f, 2.0f, 1.0f, 0.5f, 0.25f, 0.1f, 0.0f };     // slew time constant / step time; 0 = longest .. 7 = none
inline int glideIdx(float v) { return std::clamp((int)std::lround(u01(v) * 7.0f), 0, 7); }
inline int spaceIdx(float v) { return std::clamp((int)std::lround(u01(v) * 24.0f), 0, 24); }
constexpr int kNumTarget = 10;   // Samp, A.., Pitch, P.Mix, Vol, Tone, Mix, Off
inline const char* targetName(int i) { static const char* n[kNumTarget] = { "Samp", "Param 1", "Param 2", "Param 3", "Pitch", "P.Mix", "Vol", "Tone", "Mix", "Off" }; return n[std::clamp(i, 0, kNumTarget - 1)]; }
constexpr float kPatterns[8][4] = { { 0, 43, 85, 127 }, { 127, 85, 43, 0 }, { 0, 127, 0, 127 }, { 127, 0, 0, 0 },
                                    { 0, 127, 43, 85 }, { 64, 127, 64, 0 }, { 127, 0, 127, 64 }, { 30, 90, 60, 127 } };

struct Settings
{
    float vol = 64;
    int mode = 0;
    float samp = 0, p1 = 14, p2 = 50, p3 = 40, mix = 70, pitch = 64, pmix = 0, tone = 64;
    bool engage = true, run = false;
    float step[4] = { 0, 43, 85, 127 };
    float rate = 60, glide = 55, space = 127;
    int trig = 3, target = 9, pattern = 0;
    bool sync = false;
    double bpm = 0.0;                 // > 0 while a tempo is known
    bool bend = false;
    float bRot = 0, bStick = 0, bLeak = 0, bSkew = 0, bFuse = 0, bFold = 0;
    int bGen = 0;                     // 0 stock, 1 shuffle, 2 drunk
};

// ---- tables -----------------------------------------------------------------------------------------------------------------
struct SinInit
{
    float tab[2050];
    SinInit() { for (int i = 0; i < 2050; ++i) tab[i] = (float)std::sin(2.0 * 3.14159265358979 * i / 2048.0); }
};
inline const SinInit& sinInit() { static SinInit s; return s; }
inline float fastSin(const float* tab, float ph)       // ph in [0,1)
{
    const float x = ph * 2048.0f;
    const int i = (int)x;
    const float f = x - (float)i;
    const int j = i & 2047;                             // never index outside the table, whatever the phase
    return tab[j] + (tab[j + 1] - tab[j]) * f;
}
inline float fastCos(const float* tab, float ph) { ph += 0.25f; if (ph >= 1.0f) ph -= 1.0f; return fastSin(tab, ph); }

inline float herm(const float* b, int mask, float pos)
{
    const int i = (int)std::floor(pos);
    const float f = pos - (float)i;
    const float y0 = b[(i - 1) & mask], y1 = b[i & mask], y2 = b[(i + 1) & mask], y3 = b[(i + 2) & mask];
    const float c1 = 0.5f * (y2 - y0), c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3, c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
    return ((c3 * f + c2) * f + c1) * f + y1;
}
inline float lin(const float* b, int mask, float pos)
{
    const int i = (int)std::floor(pos);
    const float f = pos - (float)i;
    return b[i & mask] + (b[(i + 1) & mask] - b[i & mask]) * f;
}
inline float softClip(float x) { return x / (1.0f + std::fabs(x)); }

struct Rng
{
    uint32_t s = 0x2545F491u;
    explicit Rng(uint32_t seed = 0x2545F491u) : s(seed ? seed : 1u) {}
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }         // 0..1
    float bi() { return (float)(next() >> 8) * (1.0f / 8388608.0f) - 1.0f; }       // -1..1
};

// A two-tap windowed delay-line "speed changer": the read point slides at `speed` against the write point, two taps half a
// window apart fade in and out under a sin^2 window, so the sum is constant. Used for PITCH (speed = ratio) and the
// Stretch mode (speed = PLAY, window = SIZE).
class DualTap
{
public:
    void init(int pow2) { buf_.assign((size_t)pow2, 0.0f); mask_ = pow2 - 1; reset(); }
    void reset() { std::fill(buf_.begin(), buf_.end(), 0.0f); w_ = 0; p_ = 0.5f; }
    float run(const float* tab, float x, float speed, float L)
    {
        L = std::min(L, (float)mask_ - 4.0f);
        buf_[(size_t)w_] = x;
        const float p1 = p_ < 0.5f ? p_ + 0.5f : p_ - 0.5f;
        const float w0 = 0.5f - 0.5f * fastCos(tab, p_);
        const float d0 = std::max(2.0f, p_ * L), d1 = std::max(2.0f, p1 * L);
        const float y = w0 * herm(buf_.data(), mask_, (float)w_ - d0) + (1.0f - w0) * herm(buf_.data(), mask_, (float)w_ - d1);
        float dp = (1.0f - speed) / L;
        if (std::fabs(1.0f - speed) < 0.04f) dp += (0.5f - p_) * 0.0008f;      // near 1x settle on one clean tap
        p_ += dp;
        if (p_ >= 1.0f) p_ -= 1.0f; else if (p_ < 0.0f) p_ += 1.0f;
        w_ = (w_ + 1) & mask_;
        return y;
    }
    float phase() const { return p_; }
private:
    std::vector<float> buf_;
    int mask_ = 0, w_ = 0;
    float p_ = 0.5f;
};

// SAMP: sample-rate reduction (a fractional hold) and bit-depth reduction.
struct Crusher
{
    float acc = 0.0f, held = 0.0f;
    float run(float x, float ratio, float levels)
    {
        acc += 1.0f;
        if (acc >= ratio) { acc -= ratio; held = std::round(x * levels) / levels; }
        return held;
    }
};

struct AP2     // allpass in z^-2 (Niemitalo's Hilbert pair): y[n] = a2 (x[n] + y[n-2]) - x[n-2]
{
    float a2 = 0, x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    float run(float x) { const float y = a2 * (x + y2) - x2; x2 = x1; x1 = x; y2 = y1; y1 = y; return y; }
    void clear() { x1 = x2 = y1 = y2 = 0.0f; }
};

class Engine
{
public:
    Engine()
    {
        tab_ = sinInit().tab;
        st_.init(131072);
        ps_[0].init(8192); ps_[1].init(8192);
        pre_.assign(32768, 0.0f);
        for (int i = 0; i < 8; ++i) comb_[i].assign(4096, 0.0f);
        for (int i = 0; i < 4; ++i) ap_[i].assign(1024, 0.0f);
        fd_.assign(65536, 0.0f);
        wv_[0].assign(2048, 0.0f); wv_[1].assign(2048, 0.0f);
        skew_.assign(4096, 0.0f);
        stuck_.assign(512, 0.0f); stuckCap_.assign(512, 0.0f);
        static const float a1[4] = { 0.6923878f, 0.9360654322959f, 0.9882295226860f, 0.9987488452737f };
        static const float a2[4] = { 0.4021921162426f, 0.8561710882420f, 0.9722909545651f, 0.9952884791278f };
        for (int i = 0; i < 4; ++i) { h1_[i].a2 = a1[i] * a1[i]; h2_[i].a2 = a2[i] * a2[i]; }
        prepare(48000.0f);
    }

    // Only sets the sample rate: no allocation (the plugin calls this on the audio thread).
    void prepare(float fs)
    {
        fs_ = fs < 8000.0f ? 8000.0f : fs;
        sc_ = fs_ / 48000.0f;
        dt_ = (float)kBlk / fs_;
        reset();
    }

    void reset()
    {
        st_.reset(); ps_[0].reset(); ps_[1].reset();
        std::fill(pre_.begin(), pre_.end(), 0.0f);
        for (auto& c : comb_) std::fill(c.begin(), c.end(), 0.0f);
        for (auto& a : ap_) std::fill(a.begin(), a.end(), 0.0f);
        std::fill(fd_.begin(), fd_.end(), 0.0f);
        std::fill(wv_[0].begin(), wv_[0].end(), 0.0f); std::fill(wv_[1].begin(), wv_[1].end(), 0.0f);
        std::fill(skew_.begin(), skew_.end(), 0.0f);
        std::fill(stuck_.begin(), stuck_.end(), 0.0f); std::fill(stuckCap_.begin(), stuckCap_.end(), 0.0f);
        for (auto& h : h1_) h.clear();
        for (auto& h : h2_) h.clear();
        preW_ = 0; apW_[0] = apW_[1] = apW_[2] = apW_[3] = 0; combW_ = 0; fdW_ = 0; wvW_ = 0; skewW_ = 0; stuckW_ = 0;
        for (int i = 0; i < 8; ++i) combLp_[i] = 0.0f;
        apIn_ = 0.0f; erW_ = 0;
        crush_ = Crusher();
        ringPh_ = 0.0f; ringF_ = 440.0f; ringTgt_ = 440.0f; ringT_ = 0.0f; ringRand_ = 0.0f;
        cubeHp_ = 0.0f; svf1_ = svf2_ = 0.0f;
        shPh_ = 0.0f; hDel_ = 0.0f; fbOut_ = 0.0f;
        wvPh_ = 0.0f;
        toneLp_[0] = toneLp_[1] = 0.0f;
        stL_ = 1.0f; stSpeed_ = 1.0f; stOut_ = 0.0f;
        seqStep_ = 0; seqPh_ = 0.0f; seqVal_ = 0.0f; seqActive_ = false; seqPrevRun_ = false; seqOneDone_ = true;
        gate_ = 1.0f; seqTgtVal_ = 0.0f;
        prevOut_ = 0.0f; rngA_ = Rng(0xC0FFEE11u); rngB_ = Rng(0x9E3779B9u); rngC_ = Rng(0x7F4A7C15u); rngS_ = Rng(0x13579BDFu);
        stuckState_ = 0; stuckLeft_ = 0; stuckXf_ = 0.0f; skewLp_ = 0.0f; skewTgt_ = 0.0f; leakLp_ = 0.0f;
        engF_ = tgtEngage_; first_ = true; events_ = 0;
    }

    void set(const Settings& s)
    {
        s_ = s;
        tgtEngage_ = s.engage ? 1.0f : 0.0f;
        if (first_)
        {
            engF_ = tgtEngage_; vol_ = volGain(s.vol); mix_ = u01(s.mix); first_ = false;
            stL_ = stretchMs(s.p2) * 0.001f * fs_; stSpeed_ = stretchSpeed(s.p1);
            fdS_ = std::min(freqDelayMs(s.p3) * 0.001f * fs_, 65000.0f);
        }
    }

    // Readouts for the tests / screen
    int seqStep() const { return seqStep_; }
    bool seqActive() const { return seqActive_; }
    float seqValue() const { return seqVal_; }
    long events() const { return events_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kBlk, n - i);
            block(inL + i, inR + i, outL + i, outR + i, m);
            i += m;
        }
    }

private:
    // ---- the block: control work, then m samples ----------------------------------------------------------------------
    void block(const float* inL, const float* inR, float* outL, float* outR, int m)
    {
        const Settings& s = s_;
        const bool bent = s.bend;
        // ---- sequencer (per block)
        float eff[9] = { s.samp, s.p1, s.p2, s.p3, s.pitch, s.pmix, s.vol, s.tone, s.mix };
        float gateTgt = 1.0f;
        {
            const bool run = s.run;
            const bool rise = run && !seqPrevRun_;
            seqPrevRun_ = run;
            const float stepSamples = stepPeriod();
            if (rise)
            {
                if (s.trig == 0) { seqActive_ = true; advance(); seqPh_ = 0.0f; }                  // STEP: each tap = next step
                else { seqActive_ = true; seqStep_ = 0; seqPh_ = 0.0f; seqOneDone_ = false; seqVal_ = stepValue(0); events_++; }
            }
            if (s.trig == 0) { if (!run) seqActive_ = false; }
            else if (s.trig == 2 || s.trig == 3) { if (!run) seqActive_ = false; }
            if (seqActive_ && s.trig != 0)
            {
                seqPh_ += (float)m;
                while (seqPh_ >= stepSamples)
                {
                    seqPh_ -= stepSamples;
                    advance();
                    if (s.trig == 1 && seqStep_ == 0) { seqActive_ = false; break; }               // ONE: back to normal after 4 steps
                }
            }
            if (seqActive_)
            {
                const float k = kGlideK[glideIdx(s.glide)];
                const float tau = k * stepSamples;
                const float tgt = stepValue(seqStep_);
                if (tau <= 1.0f) seqVal_ = tgt; else seqVal_ += (tgt - seqVal_) * (1.0f - std::exp(-(float)m / tau));
                const int ti = std::clamp(s.target, 0, kNumTarget - 1);
                if (ti < 9) eff[ti] = seqVal_;
                const float sp = (float)spaceIdx(s.space) / 24.0f;                                  // 1 = no muting
                const float mute = (1.0f - sp) * 0.5f;
                const float frac = seqPh_ / stepSamples;
                if (frac > 1.0f - mute) gateTgt = 0.0f;
            }
            else seqVal_ = stepValue(seqStep_);
        }
        const float samp = eff[0], pb = eff[1], px = eff[2], py = eff[3];
        const int semis = pitchSemis(eff[4]);
        const float pmixT = semis == 0 ? 0.0f : u01(eff[5]);
        const float volT = volGain(eff[6]);
        const float toneV = eff[7];
        const float mixT = u01(eff[8]);

        // ---- per-block coefficients
        const float bits = sampBits(samp), ratio = sampHold(samp);
        const bool crush = u01(samp) > 0.004f;
        const float levels = std::pow(2.0f, bits - 1.0f);
        const float pRatio = std::pow(2.0f, (float)semis / 12.0f);
        const float Lps = 0.05f * fs_;
        const float sm = 1.0f - std::exp(-(float)m / (0.03f * fs_));            // 30 ms
        // Stretch
        const float stSpeedT = stretchSpeed(pb), stLT = stretchMs(px) * 0.001f * fs_;
        const float fbS = u01(py) * 0.93f;
        stL_ += (stLT - stL_) * sm; stSpeed_ += (stSpeedT - stSpeed_) * sm;
        // Air
        const float rt = airDecaySec(pb);
        const float soft = u01(px);
        const float apG = 0.1f + 0.6f * soft;
        const int pdly = (int)std::min(32000.0f, airPdlyMs(py) * 0.001f * fs_);
        // Ring
        ringHzT_ = ringHz(pb);
        const float rrate = ringRandHz(px), roct = ringRandOct(py);
        // Cube
        const float drive = cubeDrive(pb), oct = std::clamp((u01(pb) - 0.5f) * 2.0f, 0.0f, 1.0f) * 0.6f;
        const float fcut = std::min(cubeHz(px), 0.45f * fs_), q = cubeQ(py);
        const float gF = std::tan(kPi * fcut / fs_), kF = 1.0f / q;
        const float a1 = 1.0f / (1.0f + gF * (gF + kF)), a2 = gF * a1, a3 = gF * a2;
        const float filtBlend = std::clamp(u01(py) * 127.0f / 6.0f, 0.0f, 1.0f);
        // Freq
        const float shHz = freqShiftHz(pb);
        const float fbF = u01(px) * 0.9f;
        const float fdT = std::min(freqDelayMs(py) * 0.001f * fs_, 65000.0f);
        fdS_ += (fdT - fdS_) * sm;
        // Wave
        const float wHz = waveHz(pb);
        const float wfeed = u01(py);
        const float wcenter = (1.5f + 8.5f * (1.0f - wfeed)) * 0.001f * fs_;
        const float wswing = std::min(u01(px), 1.0f) * (wcenter - 0.1f * 0.001f * fs_);
        const float wfb = wfeed * 0.85f;
        // tone
        const float tilt = (clamp127(toneV) - 64.0f) / 63.0f;
        const bool toneOn = std::fabs(tilt) > 0.01f;
        const float gH = std::pow(2.0f, tilt * 1.5f), gL = 1.0f / gH;
        const float toneC = 1.0f - std::exp(-2.0f * kPi * 1500.0f / fs_);
        // bends
        const float bRot = bent ? u01(s.bRot) : 0.0f, bStick = bent ? u01(s.bStick) : 0.0f, bLeak = bent ? u01(s.bLeak) : 0.0f;
        const float bSkew = bent ? u01(s.bSkew) : 0.0f, bFuse = bent ? u01(s.bFuse) : 0.0f, bFold = bent ? u01(s.bFold) : 0.0f;
        if (bStick > 0.0f && stuckState_ == 0 && rngS_.uni() < bStick * 0.02f)       // a stuck buffer: grab and loop 512 samples
        {
            stuckState_ = 1; stuckLeft_ = (int)(fs_ * (0.03f + 0.25f * rngS_.uni())); stuckPos_ = 0; stuckCapFill_ = 0;
        }
        if (bSkew > 0.0f && rngC_.uni() < 0.01f) skewTgt_ = rngC_.bi();
        const float pdl = (float)pdly;
        const int combLen[8] = { (int)(1116 * sc_ * 1.0204f), (int)(1188 * sc_ * 1.0204f), (int)(1277 * sc_ * 1.0204f), (int)(1356 * sc_ * 1.0204f),
                                 (int)(1139 * sc_ * 1.0204f), (int)(1211 * sc_ * 1.0204f), (int)(1300 * sc_ * 1.0204f), (int)(1379 * sc_ * 1.0204f) };
        float cfb[8] = { 0, 0, 0, 0, 0, 0, 0, 0 };
        if (s.mode == 1) for (int c = 0; c < 8; ++c) cfb[c] = std::min(0.995f, std::pow(10.0f, -3.0f * (float)combLen[c] / (fs_ * rt)));
        const int apLen[4] = { (int)(142 * sc_), (int)(107 * sc_), (int)(379 * sc_), (int)(277 * sc_) };
        const float erT[6] = { 0.011f, 0.023f, 0.037f, 0.053f, 0.067f, 0.083f };
        const float erG[6] = { 0.5f, 0.42f, 0.35f, 0.28f, 0.2f, 0.14f };
        const float airLp = 1.0f - std::exp(-2.0f * kPi * 6000.0f / fs_);
        const float dampC = 0.35f;
        const float gateC = 1.0f - std::exp(-1.0f / (0.002f * fs_));
        const float engC = 1.0f - std::exp(-1.0f / (0.02f * fs_));
        const float mixC = 1.0f - std::exp(-1.0f / (0.01f * fs_));

        const float* tab = tab_;
        for (int k = 0; k < m; ++k)
        {
            const float dL = inL[k], dR = inR[k];
            float x = 0.5f * (dL + dR);
            if (bFuse > 0.0f) x += bFuse * 0.25f * softClip(prevOut_ * 2.0f);
            // ---- SAMP
            if (crush) x = crush_.run(x, ratio, levels);
            float wl = 0.0f, wr = 0.0f;
            switch (s.mode)
            {
            default:
            case 0:     // ---- STRETCH
            {
                const float y = st_.run(tab, x + fbS * stOut_, stSpeed_, stL_);
                stOut_ = y > 1.5f ? 1.5f : (y < -1.5f ? -1.5f : y);
                wl = wr = y;
                break;
            }
            case 1:     // ---- AIR
            {
                pre_[(size_t)preW_] = x;
                const float xin = pre_[(size_t)((preW_ - pdly) & 32767)];
                apIn_ += (xin - apIn_) * airLp;
                float a = apIn_;
                for (int j = 0; j < 4; ++j)
                {
                    const int len = std::max(1, apLen[j]);
                    float& bufv = ap_[j][(size_t)apW_[j]];
                    const float bo = bufv;
                    const float v = a + apG * bo;
                    bufv = v;
                    a = bo - apG * v;
                    if (++apW_[j] >= len) apW_[j] = 0;
                }
                float sl = 0.0f, sr = 0.0f;
                for (int c = 0; c < 8; ++c)
                {
                    const int len = std::max(1, combLen[c]);
                    const int rp = (combW_ + 4096 - len) & 4095;
                    const float o = comb_[c][(size_t)rp];
                    combLp_[c] += (o - combLp_[c]) * (1.0f - dampC);
                    comb_[c][(size_t)(combW_ & 4095)] = a + combLp_[c] * cfb[c];
                    if (c < 4) sl += o; else sr += o;
                }
                combW_ = (combW_ + 1) & 4095;
                float erl = 0.0f, err = 0.0f;
                for (int e = 0; e < 6; ++e)
                {
                    const float g = erG[e] * pre_[(size_t)((preW_ - pdly - (int)(erT[e] * fs_)) & 32767)];
                    if (e & 1) err += g; else erl += g;
                }
                preW_ = (preW_ + 1) & 32767;
                (void)pdl;
                wl = sl * 0.22f + erl * 0.5f; wr = sr * 0.22f + err * 0.5f;
                break;
            }
            case 2:     // ---- RING
            {
                if (rrate > 0.0f && roct > 0.0f)
                {
                    ringT_ += 1.0f / fs_;
                    if (ringT_ * rrate >= 1.0f) { ringT_ = 0.0f; ringRand_ = rngA_.bi(); }
                }
                else ringRand_ = 0.0f;
                // the random jump can reach 5 kHz x 2^4 = 80 kHz: keep the carrier under Nyquist, and wrap the phase
                // fully, since a step over a whole cycle left it above 1 and read past the sine table (a crash)
                ringTgt_ = std::min(ringHzT_ * std::pow(2.0f, roct * ringRand_), 0.45f * fs_);
                ringF_ += (ringTgt_ - ringF_) * 0.01f;
                ringPh_ += ringF_ / fs_; ringPh_ -= std::floor(ringPh_);
                const float y = x * fastSin(tab, ringPh_) * 1.4f;
                wl = wr = y;
                break;
            }
            case 3:     // ---- CUBE
            {
                float u = std::clamp(x * drive, -1.0f, 1.0f);
                float y = 1.5f * (u - u * u * u * (1.0f / 3.0f));
                if (oct > 0.0f) { y += oct * (2.0f * y * y - 0.5f) ; }
                cubeHp_ += (y - cubeHp_) * 0.002f; y -= cubeHp_;
                const float v3 = y - svf2_;
                const float v1 = a1 * svf1_ + a2 * v3;
                const float v2 = svf2_ + a2 * svf1_ + a3 * v3;
                svf1_ = 2.0f * v1 - svf1_; svf2_ = 2.0f * v2 - svf2_;
                y = y + (v2 - y) * filtBlend;
                y *= 0.7f / (1.0f + 0.15f * (drive - 1.0f));      // level-compensated: more DRIV does not get louder
                wl = wr = y;
                break;
            }
            case 4:     // ---- FREQ
            {
                const float rdPos = (float)fdW_ - std::max(2.0f, fdS_);
                float y = lin(fd_.data(), 65535, rdPos);   // (reads at least 2 samples back)
                float u = x + fbF * softClip(y * 1.2f);
                float c1 = u, c2 = u;
                for (int j = 0; j < 4; ++j) { c1 = h1_[j].run(c1); c2 = h2_[j].run(c2); }
                const float re = hDel_; hDel_ = c1;          // path 1 is delayed one sample against path 2 (90 degrees apart)
                shPh_ += shHz / fs_; shPh_ -= std::floor(shPh_);
                const float sh = re * fastCos(tab, shPh_) + c2 * fastSin(tab, shPh_);
                fd_[(size_t)fdW_] = sh;
                fdW_ = (fdW_ + 1) & 65535;
                wl = wr = y;
                break;
            }
            case 5:     // ---- WAVE
            {
                wvPh_ += wHz / fs_; wvPh_ -= std::floor(wvPh_);
                float ph2 = wvPh_ + 0.25f; if (ph2 >= 1.0f) ph2 -= 1.0f;
                const float d0 = wcenter + wswing * fastSin(tab, wvPh_);
                const float d1 = wcenter + wswing * fastSin(tab, ph2);
                const float o0 = lin(wv_[0].data(), 2047, (float)wvW_ - std::max(1.0f, d0));
                const float o1 = lin(wv_[1].data(), 2047, (float)wvW_ - std::max(1.0f, d1));
                wv_[0][(size_t)wvW_] = x + wfb * o0;
                wv_[1][(size_t)wvW_] = x + wfb * o1;
                wvW_ = (wvW_ + 1) & 2047;
                wl = o0; wr = o1;
                break;
            }
            }
            // ---- BENT on the wet signal
            if (bent)
            {
                if (bRot > 0.0f && rngA_.uni() < bRot * bRot * 0.002f)
                {
                    const int bit = 7 + (int)(rngA_.uni() * 7.0f);
                    auto flip = [&](float v) { int s16 = (int)std::lround(std::clamp(v, -1.0f, 1.0f) * 32767.0f); s16 ^= (1 << bit); return (float)s16 / 32767.0f; };
                    wl = flip(wl); wr = flip(wr);
                }
                if (bLeak > 0.0f)
                {
                    leakLp_ += (rngB_.bi() - leakLp_) * 0.5f;
                    wl += leakLp_ * bLeak * 0.08f; wr += leakLp_ * bLeak * 0.08f;
                }
                if (bSkew > 0.0f)
                {
                    skewLp_ += (skewTgt_ - skewLp_) * 0.00012f;
                    skew_[(size_t)skewW_] = 0.5f * (wl + wr);
                    const float d = 40.0f + (float)(bSkew * 6.0f * 0.001f * fs_) * (1.0f + skewLp_);
                    const float o = lin(skew_.data(), 4095, (float)skewW_ - std::min(d, 4000.0f));
                    skewW_ = (skewW_ + 1) & 4095;
                    wl = wl + (o - wl) * std::min(1.0f, bSkew * 1.5f); wr = wr + (o - wr) * std::min(1.0f, bSkew * 1.5f);
                }
                if (bStick > 0.0f)
                {
                    const float mono = 0.5f * (wl + wr);
                    if (stuckState_ == 1)
                    {
                        if (stuckCapFill_ < 512) { stuckCap_[(size_t)stuckCapFill_++] = mono; }
                        else
                        {
                            const float o = stuckCap_[(size_t)(stuckPos_ & 511)]; ++stuckPos_;
                            stuckXf_ = std::min(1.0f, stuckXf_ + 0.01f);
                            wl += (o - wl) * stuckXf_; wr += (o - wr) * stuckXf_;
                            if (--stuckLeft_ <= 0) stuckState_ = 2;
                        }
                    }
                    else if (stuckState_ == 2)
                    {
                        const float o = stuckCap_[(size_t)(stuckPos_ & 511)]; ++stuckPos_;
                        stuckXf_ -= 0.01f;
                        if (stuckXf_ <= 0.0f) { stuckXf_ = 0.0f; stuckState_ = 0; }
                        wl += (o - wl) * stuckXf_; wr += (o - wr) * stuckXf_;
                    }
                }
                if (bFold > 0.0f)
                {
                    auto fold = [&](float v) { v *= 1.0f + bFold * 4.0f; for (int j = 0; j < 4 && std::fabs(v) > 1.0f; ++j) v = v > 1.0f ? 2.0f - v : (v < -1.0f ? -2.0f - v : v); return std::clamp(v, -1.0f, 1.0f); };
                    wl = fold(wl); wr = fold(wr);
                }
            }
            // ---- PITCH
            pm_ += (pmixT - pm_) * mixC;
            float pl = wl, pr = wr;
            {
                const float yl = ps_[0].run(tab, wl, pRatio, Lps);
                const float yr = (s.mode == 1 || s.mode == 5) ? ps_[1].run(tab, wr, pRatio, Lps) : yl;
                if (pm_ > 1e-5f) { pl = wl + (yl - wl) * pm_; pr = wr + (yr - wr) * pm_; }
            }
            // ---- MIX (equal power), TONE, gate, VOL
            mix_ += (mixT - mix_) * mixC;
            const float gd = fastCos(tab, mix_ * 0.25f), gw = fastSin(tab, mix_ * 0.25f);
            float oL = dL * gd + pl * gw, oR = dR * gd + pr * gw;
            if (bFold > 0.0f && false) { oL = oR = 0.0f; }
            if (toneOn)
            {
                toneLp_[0] += (oL - toneLp_[0]) * toneC; toneLp_[1] += (oR - toneLp_[1]) * toneC;
                oL = toneLp_[0] * gL + (oL - toneLp_[0]) * gH; oR = toneLp_[1] * gL + (oR - toneLp_[1]) * gH;
            }
            gate_ += (gateTgt - gate_) * gateC;
            vol_ += (volT - vol_) * mixC;
            const float g = vol_ * gate_;
            oL *= g; oR *= g;
            engF_ += (tgtEngage_ - engF_) * engC;
            const float ef = engF_ > 0.9995f ? 1.0f : (engF_ < 0.0005f ? 0.0f : engF_);
            outL[k] = ef >= 1.0f ? oL : dL + (oL - dL) * ef;
            outR[k] = ef >= 1.0f ? oR : dR + (oR - dR) * ef;
            prevOut_ = 0.5f * (oL + oR);
            if (prevOut_ > 4.0f || prevOut_ < -4.0f) prevOut_ = prevOut_ > 0 ? 4.0f : -4.0f;
        }
        // keep the S&H / filter states finite
        if (!std::isfinite(svf1_) || !std::isfinite(svf2_)) { svf1_ = svf2_ = 0.0f; }
        if (!std::isfinite(stOut_)) stOut_ = 0.0f;
    }

    float stepPeriod() const
    {
        float sec;
        if (s_.sync && s_.bpm > 0.0) sec = (float)(60.0 / s_.bpm) * kDivBeats[divIndex(s_.rate)];
        else sec = 1.0f / seqHz(s_.rate);
        return std::max(16.0f, sec * fs_);
    }
    float stepValue(int i) const { return s_.pattern > 0 ? kPatterns[std::clamp(s_.pattern - 1, 0, 7)][i & 3] : clamp127(s_.step[i & 3]); }
    void advance()
    {
        events_++;
        if (s_.bGen == 1 && s_.bend) { int n = (int)(rngS_.uni() * 3.0f); seqStep_ = (seqStep_ + 1 + n) & 3; }
        else if (s_.bGen == 2 && s_.bend) { seqStep_ = std::clamp(seqStep_ + (rngS_.uni() < 0.5f ? -1 : 1), 0, 3); }
        else seqStep_ = (seqStep_ + 1) & 3;
    }

    // state
    const float* tab_ = nullptr;
    Settings s_;
    float fs_ = 48000.0f, sc_ = 1.0f, dt_ = 0.0f;
    // crusher
    Crusher crush_;
    // stretch
    DualTap st_;
    float stL_ = 1.0f, stSpeed_ = 1.0f, stOut_ = 0.0f;
    // pitch
    DualTap ps_[2];
    float pm_ = 0.0f;
    // air
    std::vector<float> pre_, comb_[8], ap_[4];
    int preW_ = 0, apW_[4] = { 0, 0, 0, 0 }, combW_ = 0, erW_ = 0;
    float combLp_[8] = { 0 }, apIn_ = 0.0f;
    // ring
    float ringPh_ = 0.0f, ringF_ = 440.0f, ringTgt_ = 440.0f, ringT_ = 0.0f, ringRand_ = 0.0f, ringHzT_ = 440.0f;
    // cube
    float cubeHp_ = 0.0f, svf1_ = 0.0f, svf2_ = 0.0f;
    // freq
    std::vector<float> fd_;
    AP2 h1_[4], h2_[4];
    int fdW_ = 0;
    float shPh_ = 0.0f, hDel_ = 0.0f, fbOut_ = 0.0f, fdS_ = 100.0f;
    // wave
    std::vector<float> wv_[2];
    int wvW_ = 0;
    float wvPh_ = 0.0f;
    // tone / out
    float toneLp_[2] = { 0, 0 };
    float mix_ = 0.5f, vol_ = 1.0f, gate_ = 1.0f, engF_ = 1.0f, tgtEngage_ = 1.0f, prevOut_ = 0.0f;
    bool first_ = true;
    // sequencer
    int seqStep_ = 0;
    float seqPh_ = 0.0f, seqVal_ = 0.0f, seqTgtVal_ = 0.0f;
    bool seqActive_ = false, seqPrevRun_ = false, seqOneDone_ = true;
    long events_ = 0;
    // bends
    Rng rngA_, rngB_, rngC_, rngS_;
    std::vector<float> skew_, stuck_, stuckCap_;
    int skewW_ = 0, stuckW_ = 0, stuckState_ = 0, stuckLeft_ = 0, stuckPos_ = 0, stuckCapFill_ = 0;
    float stuckXf_ = 0.0f, skewLp_ = 0.0f, skewTgt_ = 0.0f, leakLp_ = 0.0f;
};

}  // namespace bgz
