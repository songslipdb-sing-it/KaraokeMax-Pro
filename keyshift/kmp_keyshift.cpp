// kmp_keyshift: tiny C interface to Signalsmith Stretch (MIT licence) for
// KaraokeMax Pro live key change. Pitch only - speed is never changed.
#include "signalsmith-stretch.h"
#include <vector>

#if defined(_WIN32)
#define KS_API extern "C" __declspec(dllexport)
#else
#define KS_API extern "C" __attribute__((visibility("default")))
#endif

struct KS {
    signalsmith::stretch::SignalsmithStretch<float> s;
    int ch = 2;
    float sr = 44100.0f;
    std::vector<float*> in, out;
};

KS_API void *ks_create(int channels, int sampleRate) {
    KS *k = new KS();
    k->ch = channels;
    k->sr = (float)sampleRate;
    k->s.presetDefault(channels, (float)sampleRate);
    k->in.resize(channels); k->out.resize(channels);
    return k;
}
KS_API void ks_destroy(void *h) { delete (KS *)h; }
KS_API int ks_input_latency(void *h) { return ((KS *)h)->s.inputLatency(); }
KS_API int ks_output_latency(void *h) { return ((KS *)h)->s.outputLatency(); }
KS_API void ks_reset(void *h) { ((KS *)h)->s.reset(); }
KS_API void ks_set_semitones(void *h, float st) { KS *k = (KS *)h; k->s.setTransposeSemitones(st, 8000.0f / k->sr); }
// planar buffers: channel c starts at buf + c*n
KS_API void ks_seek(void *h, const float *buf, int n) {
    KS *k = (KS *)h;
    for (int c = 0; c < k->ch; ++c) k->in[c] = (float *)buf + (size_t)c * n;
    k->s.seek(k->in, n, 1.0);
}
KS_API void ks_process(void *h, const float *inBuf, float *outBuf, int n) {
    KS *k = (KS *)h;
    for (int c = 0; c < k->ch; ++c) {
        k->in[c] = (float *)inBuf + (size_t)c * n;
        k->out[c] = outBuf + (size_t)c * n;
    }
    k->s.process(k->in, n, k->out, n);
}
