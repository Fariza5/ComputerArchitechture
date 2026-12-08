"""Fixed numbers that describe the CHIP-8 machine.

Keeping them here (instead of typing 4096 or 0x200 all over the code)
means each number has a name and is defined in exactly one place.
"""

# ---- Memory layout ----
MEMORY_SIZE = 4096          # 4 KB of RAM, addresses 0x000 - 0xFFF
FONT_START_ADDRESS = 0x050  # where the built-in hex font is stored
PROGRAM_START_ADDRESS = 0x200  # where every CHIP-8 program (ROM) is loaded
MAX_ROM_SIZE = MEMORY_SIZE - PROGRAM_START_ADDRESS  # 3584 bytes

# ---- CPU ----
NUM_REGISTERS = 16  # V0 ... VF
STACK_SIZE = 16     # maximum depth of nested subroutine calls
NUM_KEYS = 16       # keypad keys 0x0 ... 0xF

# ---- Display ----
DISPLAY_WIDTH = 64
DISPLAY_HEIGHT = 32

# ---- Console (Week 2) ----
PIXEL_SIZE = 10                          # each CHIP-8 pixel = 10x10 square
WINDOW_WIDTH = DISPLAY_WIDTH * PIXEL_SIZE    # 640
WINDOW_HEIGHT = DISPLAY_HEIGHT * PIXEL_SIZE  # 320
FRAMES_PER_SECOND = 60
INSTRUCTIONS_PER_FRAME = 11              # professor: about 10-12

# ---- Sound ----
BEEP_FREQUENCY = 440      # Hz (musical note A)
BEEP_VOLUME = 0.25        # 0.0 - 1.0
AUDIO_SAMPLE_RATE = 44100

# ---- Team colours (variant sheet: "amber on black"), RGB ----
COLOR_PIXEL_ON = (255, 176, 0)   # amber
COLOR_PIXEL_OFF = (0, 0, 0)      # black

# ---- Font ----
# Each character is 5 bytes tall; every byte is one row of 8 pixels
# (only the left 4 bits are used). Example for "0":
#   0xF0 = 1111 0000   ****
#   0x90 = 1001 0000   *  *
#   0x90 = 1001 0000   *  *
#   0x90 = 1001 0000   *  *
#   0xF0 = 1111 0000   ****
FONT_CHAR_SIZE = 5

FONTSET = [
    0xF0, 0x90, 0x90, 0x90, 0xF0,  # 0
    0x20, 0x60, 0x20, 0x20, 0x70,  # 1
    0xF0, 0x10, 0xF0, 0x80, 0xF0,  # 2
    0xF0, 0x10, 0xF0, 0x10, 0xF0,  # 3
    0x90, 0x90, 0xF0, 0x10, 0x10,  # 4
    0xF0, 0x80, 0xF0, 0x10, 0xF0,  # 5
    0xF0, 0x80, 0xF0, 0x90, 0xF0,  # 6
    0xF0, 0x10, 0x20, 0x40, 0x40,  # 7
    0xF0, 0x90, 0xF0, 0x90, 0xF0,  # 8
    0xF0, 0x90, 0xF0, 0x10, 0xF0,  # 9
    0xF0, 0x90, 0xF0, 0x90, 0x90,  # A
    0xE0, 0x90, 0xE0, 0x90, 0xE0,  # B
    0xF0, 0x80, 0x80, 0x80, 0xF0,  # C
    0xE0, 0x90, 0x90, 0x90, 0xE0,  # D
    0xF0, 0x80, 0xF0, 0x80, 0xF0,  # E
    0xF0, 0x80, 0xF0, 0x80, 0x80   # F
]
