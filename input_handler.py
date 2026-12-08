"""Keyboard input: maps the computer keyboard to the CHIP-8 keypad and
recognises the debugging shortcuts.

CHIP-8 keypad        Computer keyboard
  1 2 3 C              1 2 3 4
  4 5 6 D              Q W E R
  7 8 9 E              A S D F
  A 0 B F              Z X C V

Careful: the computer key "4" is CHIP-8 key 0xC, and the computer
key "X" is CHIP-8 key 0x0. The VALUES below are CHIP-8 key numbers.
"""

import pygame

# computer key -> CHIP-8 key number (0x0 - 0xF)
KEY_MAP = {
    pygame.K_1: 0x1, pygame.K_2: 0x2, pygame.K_3: 0x3, pygame.K_4: 0xC,
    pygame.K_q: 0x4, pygame.K_w: 0x5, pygame.K_e: 0x6, pygame.K_r: 0xD,
    pygame.K_a: 0x7, pygame.K_s: 0x8, pygame.K_d: 0x9, pygame.K_f: 0xE,
    pygame.K_z: 0xA, pygame.K_x: 0x0, pygame.K_c: 0xB, pygame.K_v: 0xF,
}

# Debugging shortcuts (none of them is a keypad key).
ACTION_QUIT = "quit"
ACTION_PAUSE = "pause"   # P: pause / resume
ACTION_STEP = "step"     # N: execute one instruction while paused
ACTION_RESET = "reset"   # Backspace: restart and reload the ROM

CONTROL_KEYS = {
    pygame.K_p: ACTION_PAUSE,
    pygame.K_n: ACTION_STEP,
    pygame.K_BACKSPACE: ACTION_RESET,
    pygame.K_ESCAPE: ACTION_QUIT,
}


def handle_event(event, keys):
    """Process one Pygame event.

    keys is machine.keys (16 entries). A press sets the CHIP-8 key to 1,
    a release sets it back to 0. Returns a debug action or None.
    """
    if event.type == pygame.QUIT:
        return ACTION_QUIT

    if event.type == pygame.KEYDOWN:
        if event.key in KEY_MAP:
            keys[KEY_MAP[event.key]] = 1
        return CONTROL_KEYS.get(event.key)

    if event.type == pygame.KEYUP and event.key in KEY_MAP:
        keys[KEY_MAP[event.key]] = 0

    return None


def process_events(keys):
    """Handle every waiting event; return the list of debug actions."""
    actions = []
    for event in pygame.event.get():
        action = handle_event(event, keys)
        if action is not None:
            actions.append(action)
    return actions
