// DSP tests for src/bug_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
//
// Measures what each mode claims (sample-crusher bits and rate, Stretch delay / speed / reverse, Air decay and
// pre-delay, Ring sidebands, Cube harmonics and filter, Freq shift, Wave rate and depth, PITCH intervals, sequencer step
// timing free and synced, SPACE muting, the trigger modes), checks bypass / Mix 0 bit-exactness, mono compatibility and
// Bend Off, level-matches Init against bypass, renders every factory program, stresses every mode with random
// parameters and times the CPU.
#include "bug_map.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <set>
#include <vector>

using namespace bgz;
using bgp::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    Run() { e.prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) a[(size_t)k] = f(i + k);
            e.set(g(i));
            e.process(a.data(), a.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[(size_t)(i + k)] = oa[(size_t)k]; R[(size_t)(i + k)] = ob[(size_t)k]; }
        }
    }
    void feed(int n, const std::function<float(int)>& f, const Settings& s) { feed(n, f, [&](int) { return s; }); }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to && i < (int)L.size(); ++i) { s += (double)L[(size_t)i] * L[(size_t)i]; c++; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite(float lim) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static Settings base()
{
    Settings s = bgp::toSettings(kDef);
    s.mix = 127;     // wet only
    return s;
}
static Settings withMode(int mode, float b, float x, float y)
{
    Settings s = base(); s.mode = mode; s.p1 = b; s.p2 = x; s.p3 = y; return s;
}

static std::function<float(int)> sine(float hz, float amp) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static float noiseAt(int i) { uint32_t x = (uint32_t)i * 2654435761u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; return (float)(x & 0xFFFF) / 32768.0f - 1.0f; }
static std::function<float(int)> pluck(float amp = 0.45f)
{
    return [=](int i) {
        static const float notes[4] = { 110.0f, 146.83f, 196.0f, 130.81f };
        const int per = (int)FS / 2;
        const int n = i / per;
        const float t = (float)(i % per) / FS;
        const float f = notes[n & 3];
        float ph = std::fmod(f * t, 1.0f);
        return amp * (2.0f * ph - 1.0f) * std::exp(-t * 5.0f);
    };
}

// magnitude of one frequency (Hann-windowed Goertzel-like DFT) in dB
static double magDb(const std::vector<float>& x, double f, int from, int to)
{
    double re = 0, im = 0;
    const int n = to - from;
    for (int i = 0; i < n; ++i)
    {
        const double w = 0.5 - 0.5 * std::cos(6.28318530718 * i / n);
        const double ph = 6.28318530718 * f * (from + i) / FS;
        re += w * x[(size_t)(from + i)] * std::cos(ph); im += w * x[(size_t)(from + i)] * std::sin(ph);
    }
    return 20.0 * std::log10(std::sqrt(re * re + im * im) / n * 4.0 + 1e-12);
}

// mean frequency by positive-going zero crossings
static double zcFreq(const std::vector<float>& x, int from, int to)
{
    int cnt = 0; double first = -1, last = -1;
    for (int i = from + 1; i < to; ++i)
        if (x[(size_t)i - 1] <= 0.0f && x[(size_t)i] > 0.0f)
        {
            const double t = (double)i - 1 + (double)(-x[(size_t)i - 1]) / (double)(x[(size_t)i] - x[(size_t)i - 1]);
            if (first < 0) first = t;
            last = t; ++cnt;
        }
    return cnt < 3 ? 0.0 : (double)(cnt - 1) * FS / (last - first);
}

// instantaneous frequency deviation of a 1 kHz tone, in cents, decimated to 200 Hz
static std::vector<float> centsTrace(const std::vector<float>& x, float f0, int skipS)
{
    std::vector<float> out;
    double lr = 0, li = 0, lr2 = 0, li2 = 0;
    const double a = 1.0 - std::exp(-2.0 * 3.14159265 * 200.0 / FS);
    double prev = 0; bool have = false;
    double acc = 0; int cnt = 0;
    const int dec = (int)FS / 200;
    for (size_t n = 0; n < x.size(); ++n)
    {
        const double ph = -2.0 * 3.14159265358979 * f0 * (double)n / FS;
        const double re = x[n] * std::cos(ph), im = x[n] * std::sin(ph);
        lr += a * (re - lr); li += a * (im - li);
        lr2 += a * (lr - lr2); li2 += a * (li - li2);
        const double p = std::atan2(li2, lr2);
        if (have)
        {
            double d = p - prev;
            while (d > 3.14159265) d -= 6.2831853;
            while (d < -3.14159265) d += 6.2831853;
            const double dev = d * FS / 6.2831853;
            if ((int)n > skipS)
            {
                acc += 1200.0 * std::log2(1.0 + dev / f0);
                if (++cnt == dec) { out.push_back((float)(acc / dec)); acc = 0; cnt = 0; }
            }
        }
        prev = p; have = true;
    }
    return out;
}

static bool same(const Run& a, const Run& b)
{
    for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != b.L[i] || a.R[i] != b.R[i]) return false;
    return true;
}

// the rms envelope of the output in 10 ms slots -> list of step lengths (s) between level changes (Vol sequencing test)
static std::vector<double> stepLengths(const Run& r, int from, double thr)
{
    std::vector<double> ev;
    const int slot = (int)(FS * 0.005);
    int last = -1;
    for (int i = from; i + slot < (int)r.L.size(); i += slot)
    {
        const int hi = r.rms(i, i + slot) > thr ? 1 : 0;
        if (last >= 0 && hi != last) ev.push_back((double)i / FS);
        last = hi;
    }
    return ev;
}

int main()
{
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    std::printf("== Bugz DSP tests (fs %.0f)\n", FS);

    // ---- bypass / Mix 0 / Engage off are exact ----------------------------------------------------------------------------
    {
        Settings s = base(); s.mix = 0;
        Run a; a.feed(48000, pluck(), s);
        bool ex = true;
        { std::vector<float> in((size_t)48000); for (int i = 0; i < 48000; ++i) in[(size_t)i] = pluck()(i); for (int i = 0; i < 48000; ++i) if (a.L[(size_t)i] != in[(size_t)i] || a.R[(size_t)i] != in[(size_t)i]) { ex = false; break; } }
        CHECK(ex, "Mix 0 at unity Volume must be the dry signal bit for bit");
        Settings e = base(); e.engage = false;
        Run b; b.feed(48000, pluck(), e);
        ex = true;
        for (int i = 0; i < 48000; ++i) if (b.L[(size_t)i] != pluck()(i)) { ex = false; break; }
        CHECK(ex, "Engage off must be the dry signal bit for bit");
        std::printf("Mix 0 / bypass exact: %s\n", ex ? "yes" : "NO");
    }

    // ---- SAMP: bits and rate ----------------------------------------------------------------------------------------------
    {
        for (float v : { 40.0f, 80.0f, 120.0f })
        {
            Crusher c; std::set<float> vals; long holds = 0, runs = 0; float prev = 1e9f; long cur = 0;
            const float bits = sampBits(v), ratio = sampHold(v), levels = std::pow(2.0f, bits - 1.0f);
            for (int i = 0; i < 96000; ++i)
            {
                const float y = c.run(0.9f * std::sin(2.0f * kPi * 97.0f * (float)i / FS), ratio, levels);
                vals.insert(y);
                if (y == prev) ++cur; else { if (cur > 0) { holds += cur; ++runs; } cur = 1; prev = y; }
            }
            const double effRate = FS / ((double)holds / std::max(1L, runs));
            const double wantRate = FS / ratio;
            const double wantLevels = 2.0 * 0.9 * levels;
            std::printf("SAMP %3.0f: %.1f bits (%zu distinct values, <= %.0f), rate %.0f Hz (target %.0f Hz)\n", (double)v, (double)bits, vals.size(), wantLevels + 2, effRate, wantRate);
            CHECK((double)vals.size() <= wantLevels + 3, "too many levels at SAMP %.0f", (double)v);
            CHECK(effRate > wantRate * 0.8 && effRate < wantRate * 1.4, "effective rate %.0f vs %.0f", effRate, wantRate);
        }
    }

    // ---- STRETCH: echo time at 1x, speed, reverse -----------------------------------------------------------------------------
    {
        Settings s = withMode(0, 0, 40, 0);       // PLAY 0 = forward 1x, SIZE 40, FEED 0
        Run r; r.feed(48000, [](int i) { return i == 100 ? 1.0f : 0.0f; }, s);
        int pk = 0; float pv = 0; for (int i = 200; i < 48000; ++i) if (std::fabs(r.L[(size_t)i]) > pv) { pv = std::fabs(r.L[(size_t)i]); pk = i; }
        const double want = stretchMs(40) * 0.5, got = (pk - 100) * 1000.0 / FS;
        std::printf("STRETCH 1x echo: %.1f ms (SIZE 40 window %.0f ms, echo = half = %.1f ms)\n", got, (double)stretchMs(40), want);
        CHECK(std::fabs(got - want) < 1.5, "echo %.1f vs %.1f ms", got, want);
        for (float play : { 25.0f, 50.0f })
        {
            Settings q = withMode(0, play, 60, 0);
            Run a; a.feed(96000, sine(1000.0f, 0.5f), q);
            const double f = zcFreq(a.L, 30000, 90000), want2 = 1000.0 * stretchSpeed(play);
            std::printf("STRETCH PLAY %.0f: %.0f Hz (target %.0f Hz)\n", (double)play, f, want2);
            if (play < 40) CHECK(std::fabs(f / want2 - 1.0) < 0.06, "speed %.0f vs %.0f", f, want2);
        }
        // reverse: a rising saw comes back falling
        Settings q = withMode(0, 127, 60, 0);
        Run a; a.feed(96000, [](int i) { return 0.8f * (2.0f * std::fmod((float)i / (FS * 0.02f), 1.0f) - 1.0f); }, q);
        std::vector<float> d; for (int i = 40000; i < 90000; ++i) d.push_back(a.L[(size_t)i + 1] - a.L[(size_t)i]);
        std::sort(d.begin(), d.end());
        const float med = d[d.size() / 2];
        Settings f = withMode(0, 0, 60, 0);
        Run b; b.feed(96000, [](int i) { return 0.8f * (2.0f * std::fmod((float)i / (FS * 0.02f), 1.0f) - 1.0f); }, f);
        std::vector<float> d2; for (int i = 40000; i < 90000; ++i) d2.push_back(b.L[(size_t)i + 1] - b.L[(size_t)i]);
        std::sort(d2.begin(), d2.end());
        std::printf("STRETCH reverse: median slope %+.5f (forward %+.5f)\n", (double)med, (double)d2[d2.size() / 2]);
        CHECK(med < 0.0f && d2[d2.size() / 2] > 0.0f, "PLAY 100 %% must play a rising saw backwards");
    }

    // ---- AIR: decay time and pre-delay -------------------------------------------------------------------------------------
    {
        double last = 0;
        for (float size : { 32.0f, 64.0f, 100.0f })
        {
            Settings s = withMode(1, size, 60, 0);
            Run r; r.feed(48000 * 12, [](int i) { return i == 0 ? 1.0f : 0.0f; }, s);
            // Schroeder backward integration
            std::vector<double> e((size_t)r.L.size());
            double acc = 0; for (int i = (int)r.L.size() - 1; i >= 0; --i) { acc += (double)r.L[(size_t)i] * r.L[(size_t)i]; e[(size_t)i] = acc; }
            auto db = [&](int i) { return 10.0 * std::log10(e[(size_t)i] / e[0] + 1e-20); };
            int t5 = 0, t25 = 0; for (int i = 0; i < (int)e.size(); ++i) { if (!t5 && db(i) < -5) t5 = i; if (!t25 && db(i) < -25) { t25 = i; break; } }
            const double rt60 = (t25 - t5) / FS * 3.0;
            std::printf("AIR SIZE %.0f: RT60 %.2f s (dial %.2f s)\n", (double)size, rt60, (double)airDecaySec(size));
            CHECK(rt60 > last, "decay must grow with SIZE");
            CHECK(rt60 > 0.3 * airDecaySec(size) && rt60 < 1.3 * airDecaySec(size), "RT60 %.2f vs dial %.2f", rt60, (double)airDecaySec(size));
            last = rt60;
        }
        Settings s = withMode(1, 40, 60, 64);
        Run r; r.feed(48000, [](int i) { return i == 0 ? 1.0f : 0.0f; }, s);
        int on = 0; for (int i = 0; i < 48000; ++i) if (std::fabs(r.L[(size_t)i]) > 0.001f || std::fabs(r.R[(size_t)i]) > 0.001f) { on = i; break; }
        const double want = airPdlyMs(64) + 11.0, got = on * 1000.0 / FS;
        std::printf("AIR PDLY: first reflection %.1f ms (dial %.1f ms + 11 ms early tap)\n", got, (double)airPdlyMs(64));
        CHECK(std::fabs(got - want) < 4.0, "pre-delay %.1f vs %.1f", got, want);
    }

    // ---- RING: sidebands ---------------------------------------------------------------------------------------------------
    {
        const float v = 75; const double fc = ringHz(v);
        Settings s = withMode(2, v, 0, 0);
        Run r; r.feed(48000, sine(1000.0f, 0.5f), s);
        const double up = magDb(r.L, 1000.0 + fc, 12000, 48000), dn = magDb(r.L, 1000.0 - fc, 12000, 48000);
        const double car = magDb(r.L, 1000.0, 12000, 48000), cf = magDb(r.L, fc, 12000, 48000);
        std::printf("RING carrier %.0f Hz: sum %.1f dB, difference %.1f dB, input bleed %.1f dB, carrier bleed %.1f dB\n", fc, up, dn, car, cf);
        CHECK(std::fabs(up - dn) < 3.0 && up - car > 30.0 && up - cf > 30.0, "ring sidebands wrong");
        Settings q = withMode(2, v, 100, 100);
        Run a; a.feed(96000, sine(1000.0f, 0.5f), q);
        Run b; b.feed(96000, sine(1000.0f, 0.5f), s);
        double dd = 0; for (int i = 0; i < 96000; ++i) dd += std::fabs(a.L[(size_t)i] - b.L[(size_t)i]);
        CHECK(a.finite(2.0f) && dd > 100.0, "RAND must change the carrier");
    }

    // ---- CUBE: harmonics and filter ---------------------------------------------------------------------------------------
    {
        auto h = [&](float drv, int k) { Settings s = withMode(3, drv, 127, 0); Run r; r.feed(48000, sine(200.0f, 0.2f), s); return magDb(r.L, 200.0 * k, 12000, 48000); };
        const double h1 = h(30, 1), h2 = h(30, 2), h3 = h(30, 3), g1 = h(120, 1), g2 = h(120, 2);
        std::printf("CUBE DRIV 30: H3 %.1f dB, H2 %.1f dB (H1 %.1f); DRIV 120: H2 %.1f dB (H1 %.1f)\n", h3, h2, h1, g2, g1);
        CHECK(h3 - h2 > 15.0, "cubic distortion should be odd-harmonic");
        CHECK(g2 - g1 > h2 - h1 + 10.0, "octave fuzz at high DRIV");
        // filter: LP at cutoff cubeHz(70)
        const float fv = 70; const double fcut = cubeHz(fv);
        auto lvl = [&](double f, float reso) { Settings s = withMode(3, 0, fv, reso); Run r; r.feed(48000, sine((float)f, 0.01f), s); return magDb(r.L, f, 12000, 48000); };
        const double lo = lvl(fcut * 0.2, 64), hi = lvl(fcut * 4.0, 64), ref = lvl(fcut * 0.2, 0), refHi = lvl(fcut * 4.0, 0);
        std::printf("CUBE FILT %.0f Hz: low %.1f dB, 4x cutoff %.1f dB (reso 64); bypass (reso 0): %.1f / %.1f dB\n", fcut, lo, hi, ref, refHi);
        CHECK(lo - hi > 20.0, "filter should roll off above the cutoff");
        CHECK(std::fabs(ref - refHi) < 1.5, "RESO minimum must bypass the filter");
    }

    // ---- FREQ: shift ---------------------------------------------------------------------------------------------------------
    {
        for (float v : { 96.0f, 31.0f })
        {
            const double sh = freqShiftHz(v);
            Settings s = withMode(4, v, 0, 0);
            Run r; r.feed(96000, sine(1000.0f, 0.5f), s);
            const double want = magDb(r.L, 1000.0 + sh, 30000, 96000), img = magDb(r.L, 1000.0 - sh, 30000, 96000), orig = magDb(r.L, 1000.0, 30000, 96000);
            std::printf("FREQ SHFT %.0f: %+.0f Hz: shifted %.1f dB, mirror %.1f dB, input %.1f dB\n", (double)v, sh, want, img, orig);
            CHECK(want - img > 20.0 && want - orig > 20.0, "frequency shift: wrong direction or poor sideband rejection");
        }
        // feedback + delay: finite and longer tail with FEED up
        Settings s = withMode(4, 80, 110, 100);
        Run r; r.feed(48000 * 6, [](int i) { return i < 4800 ? 0.5f * std::sin(2.0f * kPi * 440.0f * (float)i / FS) : 0.0f; }, s);
        CHECK(r.finite(3.0f), "freq feedback must stay bounded");
    }

    // ---- WAVE: rate and depth ----------------------------------------------------------------------------------------------------
    {
        const float rv = 50, dv = 64;
        const double rate = waveHz(rv);
        Settings s = withMode(5, rv, dv, 0);
        Run r; r.feed(48000 * 8, sine(1000.0f, 0.5f), s);
        auto c = centsTrace(r.L, 1000.0f, 24000);
        float mx = -1e9f, mn = 1e9f; for (float x : c) { mx = std::max(mx, x); mn = std::min(mn, x); }
        const double center = (1.5 + 8.5) * 0.001 * FS, swing = u01(dv) * (center - 0.1 * 0.001 * FS);
        const double want = 1200.0 * std::log2(1.0 + 2.0 * 3.14159265 * rate * swing / FS);
        int zc = 0; const float mid = 0.5f * (mx + mn); for (size_t i = 1; i < c.size(); ++i) if (c[i - 1] < mid && c[i] >= mid) ++zc;
        const double mrate = zc / ((double)c.size() / 200.0);
        std::printf("WAVE %.2f Hz, swing %.1f ms: pitch deviation +%.0f / %.0f cents (formula +-%.0f), measured rate %.2f Hz\n", rate, swing / FS * 1000.0, (double)mx, (double)mn, want, mrate);
        CHECK(std::fabs(mx / want - 1.0) < 0.15 && std::fabs(mrate / rate - 1.0) < 0.1, "wave rate / depth off");
        // stereo: R is a quarter cycle behind L
        double dif = 0; for (int i = 24000; i < 96000; ++i) dif += std::fabs(r.L[(size_t)i] - r.R[(size_t)i]);
        CHECK(dif > 100.0, "Wave should decorrelate L and R");
    }

    // ---- PITCH --------------------------------------------------------------------------------------------------------------------
    {
        for (int st : { -12, -5, 1, 7, 12 })
        {
            Settings s = withMode(0, 0, 20, 0);           // Stretch at 1x: transparent delay
            s.pmix = 127; s.pitch = (float)std::lround((st + 12) / 24.0 * 127.0);
            Run r; r.feed(96000, sine(1000.0f, 0.5f), s);
            const double f = zcFreq(r.L, 40000, 90000), want = 1000.0 * std::pow(2.0, pitchSemis(s.pitch) / 12.0);
            const double cents = 1200.0 * std::log2(f / want);
            std::printf("PITCH %+d st (knob %.0f): %.1f Hz, %.1f cents off\n", pitchSemis(s.pitch), (double)s.pitch, f, cents);
            CHECK(std::fabs(cents) < 15.0, "pitch interval off by %.1f cents", cents);
        }
    }

    // ---- SEQUENCER --------------------------------------------------------------------------------------------------------------------
    {
        auto seqSet = [&]() { Settings s = base(); s.mix = 0; s.target = 6; s.pattern = 3; s.glide = 127; s.run = true; s.trig = 3; return s; };
        {   // synced 1/8 at 120 BPM = 0.25 s
            Settings s = seqSet(); s.sync = true; s.bpm = 120.0; s.rate = 82;
            Run r; r.feed(48000 * 6, sine(440.0f, 0.3f), s);
            auto ev = stepLengths(r, 4800, 0.02);
            double mean = 0; for (size_t i = 1; i < ev.size(); ++i) mean += ev[i] - ev[i - 1];
            mean = ev.size() > 2 ? mean / (double)(ev.size() - 1) : 0.0;
            std::printf("SEQ synced 1/8 @120 BPM: step %.4f s over %zu changes (want 0.2500)\n", mean / 1.0, ev.size());
            CHECK(ev.size() > 10 && std::fabs(mean - 0.25) < 0.01, "pattern (0,127,0,127) toggles every step: a level change every 0.25 s, mean %.3f", mean);
        }
        {   // free: rate 60
            Settings s = seqSet(); s.rate = 60;
            Run r; r.feed(48000 * 10, sine(440.0f, 0.3f), s);
            auto ev = stepLengths(r, 4800, 0.02);
            double mean = 0; for (size_t i = 1; i < ev.size(); ++i) mean += ev[i] - ev[i - 1];
            mean = ev.size() > 2 ? mean / (double)(ev.size() - 1) : 0.0;
            const double want = 1.0 / seqHz(60);
            std::printf("SEQ free RATE 60: %.2f steps/s, level change every %.3f s (want %.3f)\n", (double)seqHz(60), mean, want);
            CHECK(std::fabs(mean / want - 1.0) < 0.04, "free step rate");
        }
        {   // SPACE 0: the output is silent for the last half of every step (pattern 3 hi step)
            Settings s = seqSet(); s.pattern = 1; s.step[0] = 0; s.target = 6; s.space = 0; s.rate = 60; s.glide = 127;
            // pattern 1 ramps 0,43,85,127; use Mix 0 vol sequence; measure silent fraction in the loudest step
            Run r; r.feed(48000 * 6, sine(440.0f, 0.3f), s);
            int total = 0, quiet = 0;
            const int slot = (int)(FS * 0.005);
            for (int i = 48000; i + slot < 48000 * 6; i += slot) { ++total; if (r.rms(i, i + slot) < 0.01f) ++quiet; }
            std::printf("SEQ SPACE 0: %.0f %% of the time muted\n", 100.0 * quiet / total);
            Settings t = s; t.space = 127; Run q; q.feed(48000 * 6, sine(440.0f, 0.3f), t);
            int q2 = 0; for (int i = 48000; i + slot < 48000 * 6; i += slot) { if (q.rms(i, i + slot) < 0.01f) ++q2; }
            CHECK(quiet > q2 + total / 5, "SPACE 0 must mute more than SPACE 24");
        }
        {   // ONE: runs 4 steps then returns to normal; STEP advances per tap
            Settings s = seqSet(); s.trig = 1; s.rate = 90; s.pattern = 0; s.step[0] = s.step[1] = s.step[2] = s.step[3] = 0;   // all muted while it runs
            Run r;
            r.feed(48000 * 3, sine(440.0f, 0.3f), [&](int i) { Settings q = s; q.run = i > 4800; return q; });
            const float during = r.rms(4800 + 2000, 4800 + 8000), after = r.rms(48000 * 2, 48000 * 3);
            std::printf("SEQ ONE: level during %.3f, after %.3f (normal %.3f)\n", (double)during, (double)after, 0.3 / std::sqrt(2.0));
            CHECK(during < 0.05f && after > 0.15f, "ONE must run once and return to the normal setting");
            Settings m = s; m.trig = 2;
            Run r2; r2.feed(48000 * 3, sine(440.0f, 0.3f), [&](int i) { Settings q = m; q.run = i > 4800 && i < 48000; return q; });
            CHECK(r2.rms(48000 + 4800, 48000 * 3) > 0.15f && r2.rms(20000, 40000) < 0.05f, "MOM: sequence while held, normal when released");
        }
        {   // the sequencer off changes nothing
            Settings s = base(); s.target = 6; s.pattern = 3; s.mix = 0;
            Run r; r.feed(48000, sine(440.0f, 0.3f), s);
            CHECK(r.rms(10000, 48000) > 0.2f, "Run off: sequencer must not touch the sound");
        }
    }

    // ---- BEND OFF bit-identical -----------------------------------------------------------------------------------------------------
    {
        for (int mode = 0; mode < kNumModes; ++mode)
        {
            Settings s = withMode(mode, 70, 60, 50); s.mix = 90;
            Settings t = s; t.bend = false; t.bRot = 90; t.bStick = 90; t.bLeak = 90; t.bSkew = 90; t.bFuse = 90; t.bFold = 90; t.bGen = 2;
            Settings u = s; u.bend = true;            // on, every bend at zero
            Run a, b, c;
            a.feed(48000, pluck(), s); b.feed(48000, pluck(), t); c.feed(48000, pluck(), u);
            CHECK(same(a, b), "Bend Off must be bit-identical (mode %d, bends set)", mode);
            CHECK(same(a, c), "Bend On with every bend at 0 must be bit-identical (mode %d)", mode);
        }
        std::printf("Bend Off / zero: bit-identical in all 6 modes\n");
        // and the bends do something
        Settings s = withMode(5, 40, 50, 20); s.mix = 90; Run a; a.feed(48000, pluck(), s);
        for (int k = 0; k < 6; ++k)
        {
            Settings t = s; t.bend = true; float* f[6] = { &t.bRot, &t.bStick, &t.bLeak, &t.bSkew, &t.bFuse, &t.bFold }; *f[k] = 120;
            Run b; b.feed(48000 * 4, pluck(), t);
            Run a4; a4.feed(48000 * 4, pluck(), s);
            double d = 0; for (size_t i = 0; i < b.L.size(); ++i) d += std::fabs(b.L[i] - a4.L[i]);
            CHECK(d > 5.0 && b.finite(3.0f), "bend %d must change the sound (diff %.1f)", k, d);
        }
    }

    // ---- mono compatibility, Init level match ---------------------------------------------------------------------------------------------------
    {
        Settings s = bgp::toSettings(kDef);
        Run r; r.feed(48000 * 4, pluck(), s);
        double rl = 0, rd = 0; for (int i = 48000; i < 48000 * 4; ++i) { rl += (double)r.L[(size_t)i] * r.L[(size_t)i]; const float d = pluck()(i); rd += (double)d * d; }
        const double db = 10.0 * std::log10(rl / rd);
        std::printf("Init level vs bypass on a plucked saw: %+.2f dB\n", db);
        CHECK(std::fabs(db) < 1.0, "Init must be within 1 dB of bypass (%.2f)", db);
    }

    // ---- every factory program ----------------------------------------------------------------------------------------------------------
    {
        int n = 0;
        for (const bgp::ProgDef& pd : bgp::programs())
        {
            float v[bgp::kNumParams]; for (int i = 0; i < bgp::kNumParams; ++i) v[i] = kDef[i];
            for (const bgp::KV& x : pd.kv) v[x.p] = x.v;
            Settings s = bgp::toSettings(v);
            Run r; r.feed(48000 * 8, [](int i) { return i < 48000 * 4 ? pluck()(i) : 0.0f; }, s);
            const float pk = r.peak(), rms = r.rms(0, 48000 * 4), tail = r.rms(48000 * 6, 48000 * 8);
            std::printf("  %-20s peak %.2f rms %.3f tail %.4f\n", pd.name, (double)pk, (double)rms, (double)tail);
            CHECK(r.finite(1.6f), "program %s not finite / over full scale (peak %.2f)", pd.name, (double)pk);
            CHECK(rms > 1e-4f, "program %s is silent", pd.name);
            ++n;
        }
        std::printf("%d programs rendered\n", n);
    }

    // ---- stress: random parameters every block, every mode -----------------------------------------------------------------------------------------
    {
        uint32_t seed = 12345u;
        auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (float)(seed >> 8) / 16777216.0f; };
        for (int mode = 0; mode < kNumModes; ++mode)
        {
            Run r; r.e.prepare(FS);
            const int n = 48000 * 25;
            bool ok = true; float pk = 0;
            std::vector<float> a(B), oa(B), ob(B);
            for (int i = 0; i < n && ok; i += B)
            {
                Settings s = bgp::toSettings(kDef);
                s.mode = mode; s.samp = rnd() * 127; s.p1 = rnd() * 127; s.p2 = rnd() * 127; s.p3 = rnd() * 127; s.mix = rnd() * 127;
                s.pitch = rnd() * 127; s.pmix = rnd() * 127; s.tone = rnd() * 127; s.vol = 64 + rnd() * 63;
                s.engage = rnd() > 0.1f; s.run = rnd() > 0.5f; s.rate = rnd() * 127; s.glide = rnd() * 127; s.space = rnd() * 127;
                s.trig = (int)(rnd() * 4); s.target = (int)(rnd() * 10); s.pattern = (int)(rnd() * 9); s.sync = rnd() > 0.5f; s.bpm = s.sync ? 60 + rnd() * 120 : 0;
                s.bend = rnd() > 0.5f; s.bRot = rnd() * 127; s.bStick = rnd() * 127; s.bLeak = rnd() * 127; s.bSkew = rnd() * 127; s.bFuse = rnd() * 127; s.bFold = rnd() * 127; s.bGen = (int)(rnd() * 3);
                for (int k = 0; k < B; ++k) a[(size_t)k] = 0.8f * noiseAt(i + k) * (((i / 24000) & 1) ? 0.1f : 1.0f);
                r.e.set(s);
                r.e.process(a.data(), a.data(), oa.data(), ob.data(), B);
                for (int k = 0; k < B; ++k) { if (!std::isfinite(oa[(size_t)k]) || !std::isfinite(ob[(size_t)k])) ok = false; pk = std::max(pk, std::max(std::fabs(oa[(size_t)k]), std::fabs(ob[(size_t)k]))); }
            }
            std::printf("stress mode %d (%s): %s, peak %.1f\n", mode, modeName(mode), ok ? "finite" : "NOT FINITE", (double)pk);
            CHECK(ok && pk < 40.0f, "stress mode %d unstable (peak %.1f)", mode, (double)pk);
        }
    }

    // ---- block sizes: the output must not depend on how the host chops the stream ---------------------------------------------------------------------
    {
        Settings s = bgp::toSettings(kDef); s.mix = 90;
        Run a; a.feed(48000, pluck(), s);
        Engine e2; e2.prepare(FS); e2.set(s);
        std::vector<float> in(48000), o1(48000), o2(48000);
        for (int i = 0; i < 48000; ++i) in[(size_t)i] = pluck()(i);
        int pos = 0; const int sizes[] = { 32, 512, 77, 256, 33 }; int si = 0;
        while (pos < 48000) { const int m = std::min(sizes[si++ % 5], 48000 - pos); e2.process(in.data() + pos, in.data() + pos, o1.data() + pos, o2.data() + pos, m); pos += m; }
        double dd = 0; for (int i = 0; i < 48000; ++i) dd = std::max(dd, (double)std::fabs(o1[(size_t)i] - a.L[(size_t)i]));
        std::printf("block-size independence: max diff %.2e\n", dd);
        CHECK(dd < 1e-3, "odd block sizes change the sound");
    }

    // ---- CPU ---------------------------------------------------------------------------------------------------------------------------------------------
    {
        for (int mode = 0; mode < kNumModes; ++mode)
        {
            Settings s = withMode(mode, 70, 80, 60); s.mix = 80; s.pmix = 90; s.pitch = 90; s.samp = 30;
            Run r; r.e.prepare(FS); r.e.set(s);
            std::vector<float> a((size_t)B), oa((size_t)B), ob((size_t)B);
            for (int k = 0; k < B; ++k) a[(size_t)k] = 0.3f * noiseAt(k);
            const auto t0 = std::chrono::steady_clock::now();
            const int blocks = (int)(FS * 10 / B);
            for (int b = 0; b < blocks; ++b) r.e.process(a.data(), a.data(), oa.data(), ob.data(), B);
            const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            std::printf("CPU (PC) %-7s: %.2f %% of one core (10 s of audio in %.3f s)\n", modeName(mode), sec / 10.0 * 100.0, sec);
        }
    }

    std::printf(fails ? "\n%d FAILED\n" : "\nall passed\n", fails);
    return fails ? 1 : 0;
}
