// Private offline build. No audio libraries, recordings or network fetches.
#include "audio.h"
unsigned long FETCH_EVENT = ~0UL;
void audio_init(void) {}
void audio_free(void) {}
void audio_play(const char *name, float volume) {}
void audio_music_fade_to(float seconds, const char *name) {}
void audio_music_fade_in(float seconds) {}
void audio_music_fade_out(float seconds) {}
void audio_music_stop(void) {}
void audio_timer(float seconds) {}
void audio_volume(int sound, int music) {}
