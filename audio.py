"""Sound: a continuous beep while the CHIP-8 sound timer is above zero.

We create one short square-wave sound and let Pygame loop it forever
(play(loops=-1)). Pygame plays it in the background, so the CPU and
the window never wait for the sound.
"""

from array import array

import pygame

from constants import AUDIO_SAMPLE_RATE, BEEP_FREQUENCY, BEEP_VOLUME


class Beeper:

    def __init__(self):
        self.playing = False
        self.sound = None
        try:
            pygame.mixer.init(frequency=AUDIO_SAMPLE_RATE, size=-16, channels=1)
            # The sound card may give us different settings than we asked
            # for (e.g. stereo on Windows), so read back what we really got.
            sample_rate, _, channels = pygame.mixer.get_init()
            wave = self.make_square_wave(sample_rate, channels)
            self.sound = pygame.mixer.Sound(buffer=wave)
        except pygame.error as error:
            # No sound card / audio device: keep running silently.
            print(f"Sound disabled: {error}")

    @staticmethod
    def make_square_wave(sample_rate, channels):
        """A square wave: half of each period high, half low.

        With stereo (channels = 2) every sample must be written twice
        (left, right); otherwise the pitch would double.
        """
        samples_per_period = sample_rate // BEEP_FREQUENCY
        amplitude = int(32767 * BEEP_VOLUME)  # 16-bit signed samples
        half = samples_per_period // 2
        period = [amplitude] * half + [-amplitude] * (samples_per_period - half)
        wave = []
        for sample in period * 50:  # 50 periods, about 0.11 s, looped
            wave.extend([sample] * channels)
        return array("h", wave)

    def update(self, should_beep):
        """Call once per frame with: sound_timer > 0."""
        if self.sound is None:
            return
        if should_beep and not self.playing:
            self.sound.play(loops=-1)  # -1 = repeat until stopped
            self.playing = True
        elif not should_beep and self.playing:
            self.sound.stop()
            self.playing = False
