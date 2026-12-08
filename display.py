"""Graphics: shows the CHIP-8 display array in a Pygame window.

The CPU only changes 0s and 1s in machine.display. This class just
looks at that array and paints every ON pixel as a 10x10 amber square.
"""

import pygame

from constants import (
    COLOR_PIXEL_OFF,
    COLOR_PIXEL_ON,
    PIXEL_SIZE,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)


class Display:

    def __init__(self, title="CHIP-8"):
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.set_title(title)

    def set_title(self, title):
        pygame.display.set_caption(title)

    def draw(self, pixels):
        """pixels is machine.display: 32 rows of 64 values (0 or 1)."""
        self.screen.fill(COLOR_PIXEL_OFF)  # clear the window to black
        for y, row in enumerate(pixels):
            for x, pixel in enumerate(row):
                if pixel:
                    # CHIP-8 pixel (x, y) -> window square starting at
                    # (x * 10, y * 10), 10 pixels wide and 10 tall.
                    square = (x * PIXEL_SIZE, y * PIXEL_SIZE, PIXEL_SIZE, PIXEL_SIZE)
                    self.screen.fill(COLOR_PIXEL_ON, square)
        pygame.display.flip()  # show the finished picture
