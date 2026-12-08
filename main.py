"""CHIP-8 emulator entry point.

Graphical console (Week 2, default):
    python main.py roms/ibm_logo.ch8
    python main.py roms/ibm_logo.ch8 --trace        # print every instruction
    python main.py roms/ibm_logo.ch8 --paused       # start paused (use N to step)

Terminal mode (Week 1): run N instructions and print the screen as text:
    python main.py roms/ibm_logo.ch8 --text --cycles 1000
"""

import argparse
import os
import sys

from chip8 import Chip8, Chip8Error
from constants import FRAMES_PER_SECOND, INSTRUCTIONS_PER_FRAME


def run_text_mode(machine, cycles):
    try:
        for _ in range(cycles):
            machine.cycle()
    except Chip8Error as error:
        print(f"CPU stopped: {error}")
    print(machine.display_to_text())


def run_console(machine, instructions_per_frame, start_paused):
    # Pygame is imported here so text mode works without opening a window.
    import pygame
    from audio import Beeper
    from debugger import Debugger
    from display import Display
    from input_handler import ACTION_QUIT, process_events

    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    pygame.init()
    rom_name = os.path.basename(machine.rom_path)
    display = Display(f"CHIP-8 - {rom_name}")
    beeper = Beeper()
    debugger = Debugger(machine, start_paused)
    clock = pygame.time.Clock()
    shown_paused = None

    running = True
    while running:
        # 1. Input: update machine.keys and collect debug actions.
        for action in process_events(machine.keys):
            if action == ACTION_QUIT:
                running = False
            else:
                debugger.handle(action)

        # 2. CPU: ~11 instructions + one timer tick (skipped while paused).
        debugger.run_frame(instructions_per_frame)

        # 3. Output: picture and sound.
        display.draw(machine.display)
        beeper.update(machine.sound_timer > 0 and not debugger.paused)

        if debugger.paused != shown_paused:
            suffix = "  [PAUSED - N: step, P: resume]" if debugger.paused else ""
            display.set_title(f"CHIP-8 - {rom_name}{suffix}")
            shown_paused = debugger.paused

        # 4. Wait so that the loop runs 60 times per second.
        clock.tick(FRAMES_PER_SECOND)

    pygame.quit()


def main():
    parser = argparse.ArgumentParser(description="CHIP-8 emulator")
    parser.add_argument("rom", help="path to a .ch8 ROM file")
    parser.add_argument("--trace", action="store_true",
                        help="print PC, opcode and registers for every instruction")
    parser.add_argument("--paused", action="store_true",
                        help="start paused (press N to step, P to run)")
    parser.add_argument("--ipf", type=int, default=INSTRUCTIONS_PER_FRAME,
                        help=f"instructions per frame (default {INSTRUCTIONS_PER_FRAME})")
    parser.add_argument("--text", action="store_true",
                        help="terminal mode: no window, print the screen as text")
    parser.add_argument("--cycles", type=int, default=1000,
                        help="instructions to run in --text mode (default 1000)")
    args = parser.parse_args()

    machine = Chip8(trace=args.trace)
    try:
        machine.load_rom(args.rom)
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}")
        sys.exit(1)

    if args.text:
        run_text_mode(machine, args.cycles)
    else:
        run_console(machine, args.ipf, args.paused)


if __name__ == "__main__":
    main()
