// Bugz.cpp - Bugz: a six-mode glitch / mangling insert effect with a mini-sequencer for standalone MPCs, modelled on the
// Syntax Error 2 pedal.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/bug_engine.h (signal flow in its header), the parameter list in src/bug_params.h, the defaults /
// settings map / factory programs in src/bug_map.h (shared with the tests). This file feeds the engine, follows the MPC
// tempo and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Bugz never calls the host (the exception: a short report after a preset pick, see gc_preset_report.h), never writes its own parameters and starts no threads.
// prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag and the
// engine is reset at the start of the next block, on the audio thread.
//
// MIDI: the MPC gives effects no MIDI, so there is no MIDI code (the pedal's CC chart is in docs/CC-MAP.md).

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "bug_engine.h"
#include "bug_map.h"
#include "bug_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace bgp;

class Bugz : public mpc::Plugin
{
public:
    Bugz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("volume", "Volume", kVolume);
        // pedal face
        addParam(choiceParam("mode", "Mode", { "Stretch", "Air", "Ring", "Cube", "Freq", "Wave" }, (int)kDef[kMode]));
        knob("samp", "A Samp", kSamp);
        knob("param1", "B Param 1", kParam1);
        knob("param2", "X Param 2", kParam2);
        knob("param3", "Y Param 3", kParam3);
        knob("mix", "Mix", kMix);
        // ALT page
        knob("pitch", "Pitch", kPitch);
        knob("pmix", "P.Mix", kPMix);
        knob("tone", "Tone", kTone);
        // footswitches
        sw("engage", "Engage", kEngage);
        sw("run", "Run", kRun);
        // SEQ page
        knob("stepa", "Step A", kStepA);
        knob("stepb", "Step B", kStepB);
        knob("stepc", "Step C", kStepC);
        knob("stepd", "Step D", kStepD);
        knob("seqrate", "Rate", kSeqRate);
        knob("glide", "Glide", kGlide);
        knob("space", "Space", kSpace);
        addParam(choiceParam("trig", "Trig", { "Step", "One", "Mom", "Togg" }, (int)kDef[kTrig]));
        addParam(choiceParam("target", "Target", { "Samp", "Param 1", "Param 2", "Param 3", "Pitch", "P.Mix", "Vol", "Tone", "Mix", "Off" }, (int)kDef[kTarget]));
        addParam(choiceParam("pattern", "Pattern", { "---", "1", "2", "3", "4", "5", "6", "7", "8" }, (int)kDef[kPattern]));
        // ours
        sw("sync", "Sync", kSync);
        // BENT page: circuit bends on the board. Plugin-only; inert while Bend is down.
        knob("b_rot", "Rot", kBRot);              // bit rot: a stray bit flips in the sample memory
        knob("b_stick", "Stick", kBStick);        // a stuck buffer: now and then a few ms loop on the spot
        knob("b_leak", "Leak", kBLeak);           // a leaky supply: hiss on the wet signal
        knob("b_skew", "Skew", kBSkew);           // a drifting clock: a slow random wobble on the wet signal
        knob("b_fuse", "Fuse", kBFuse);           // output bodged back into the input
        knob("b_fold", "Fold", kBFold);           // a wavefolder bodged onto the output of the DSP
        addParam(choiceParam("b_gen", "Gen", { "Stock", "Shuffle", "Drunk" }, 0));   // the sequencer's firmware
        addParam(boolParam("b_bend", "Bend", false));                                 // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Bugz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        bgz::Settings s = toSettings(v);
        double bpm = 0.0;
        if (s.sync && ctx.transport.playing && ctx.transport.tempoValid) bpm = std::clamp(ctx.transport.bpm, 20.0, 400.0);
        s.bpm = bpm;
        lastBpm_.store((float)bpm, std::memory_order_relaxed);
        engine_.set(s);

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        const int mode = std::clamp((int)std::lround(param(kMode).toPlain(getNormalised(kMode))), 0, bgz::kNumModes - 1);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto hz = [&](float f) { if (f < 100.0f) std::snprintf(buf, sizeof buf, "%.1f Hz", (double)f); else if (f < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f Hz", (double)f); else std::snprintf(buf, sizeof buf, "%.2f kHz", (double)f / 1000.0); return std::string(buf); };
        auto ms = [&](float t) { if (t < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f ms", (double)t); else std::snprintf(buf, sizeof buf, "%.2f s", (double)t / 1000.0); return std::string(buf); };
        auto modeCtl = [&](float vv, int k) -> std::string      // B, X, Y: what they mean in this mode
        {
            switch (mode)
            {
                case 0: if (k == 0) { const float sp = bgz::stretchSpeed(vv); std::snprintf(buf, sizeof buf, "%+.2fx", (double)sp); return buf; }
                        if (k == 1) return ms(bgz::stretchMs(vv)); return pct(vv);
                case 1: if (k == 0) { std::snprintf(buf, sizeof buf, "%.1f s", (double)bgz::airDecaySec(vv)); return buf; }
                        if (k == 1) return pct(vv); return ms(bgz::airPdlyMs(vv));
                case 2: if (k == 0) return hz(bgz::ringHz(vv));
                        if (k == 1) { const float r = bgz::ringRandHz(vv); if (r <= 0.0f) return "Off"; return hz(r); }
                        std::snprintf(buf, sizeof buf, "%.1f oct", (double)bgz::ringRandOct(vv)); return buf;
                case 3: if (k == 0) { std::snprintf(buf, sizeof buf, "x%.1f", (double)bgz::cubeDrive(vv)); return buf; }
                        if (k == 1) return hz(bgz::cubeHz(vv));
                        if (bgz::u01(vv) < 0.01f) return "Bypass"; std::snprintf(buf, sizeof buf, "Q %.1f", (double)bgz::cubeQ(vv)); return buf;
                case 4: if (k == 0) { const float f = bgz::freqShiftHz(vv); std::snprintf(buf, sizeof buf, "%+.0f Hz", (double)f); return buf; }
                        if (k == 1) return pct(vv); return ms(bgz::freqDelayMs(vv));
                default: if (k == 0) return hz(bgz::waveHz(vv));
                        if (k == 1) return pct(vv); return pct(vv);
            }
        };
        switch (index)
        {
            case kVolume:
            {
                const float g = bgz::volGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kSamp:
            {
                if (bgz::u01(v) <= 0.004f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%.0f bit %.1fk", (double)bgz::sampBits(v), (double)(fs_ / bgz::sampHold(v) / 1000.0));
                out = buf; return true;
            }
            case kParam1: out = modeCtl(v, 0); return true;
            case kParam2: out = modeCtl(v, 1); return true;
            case kParam3: out = modeCtl(v, 2); return true;
            case kMix: case kPMix: out = pct(v); return true;
            case kPitch:
            {
                const int st = bgz::pitchSemis(v);
                std::snprintf(buf, sizeof buf, "%+d st", st); out = buf; return true;
            }
            case kTone:
            {
                const int t = (int)std::lround((v - 64.0f) / 63.0f * 100.0f);
                if (t == 0) out = "Flat"; else { std::snprintf(buf, sizeof buf, "%+d %%", t); out = buf; }
                return true;
            }
            case kStepA: case kStepB: case kStepC: case kStepD: std::snprintf(buf, sizeof buf, "%d", iv); out = buf; return true;
            case kSeqRate:
            {
                if (getBool(kSync) && lastBpm_.load(std::memory_order_relaxed) > 0.0f) { out = bgz::divName(bgz::divIndex(v)); return true; }
                std::snprintf(buf, sizeof buf, "%d", (int)std::lround(bgz::u01(v) * 1023.0f)); out = buf; return true;
            }
            case kGlide: std::snprintf(buf, sizeof buf, "%d", bgz::glideIdx(v)); out = buf; return true;
            case kSpace: std::snprintf(buf, sizeof buf, "%d", bgz::spaceIdx(v)); out = buf; return true;
            case kBRot: case kBStick: case kBLeak: case kBSkew: case kBFuse: case kBFold:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Bugz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('B', 'u', 'g', 'z');   // == "uid" in plugin.json
        i.version = 1050;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    bgz::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<float> lastBpm_{ 0.0f };
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Bugz)
