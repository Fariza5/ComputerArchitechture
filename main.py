"""Week 1 terminal runner: run a ROM for a number of instructions, then
print the CHIP-8 display as text.

Examples:
    python main.py roms/ibm_logo.ch8
    python main.py roms/ibm_logo.ch8 --trace --cycles 30
"""

import argparse
import sys

from chip8 import Chip8, Chip8Error


def main():
    parser = argparse.ArgumentParser(description="CHIP-8 emulator (terminal mode)")
    parser.add_argument("rom", help="path to a .ch8 ROM file")
    parser.add_argument("--trace", action="store_true",
                        help="print PC, opcode and registers for every instruction")
    parser.add_argument("--cycles", type=int, default=1000,
                        help="how many instructions to execute (default 1000)")
    args = parser.parse_args()

    machine = Chip8(trace=args.trace)
    try:
        machine.load_rom(args.rom)
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}")
        sys.exit(1)

    try:
        for _ in range(args.cycles):
            machine.cycle()
    except Chip8Error as error:
        print(f"CPU stopped: {error}")

    print(machine.display_to_text())


if __name__ == "__main__":
    main()
