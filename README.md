# CHIP-8 Emulator — COMP 3021 Computer Architecture (Team A)

A CHIP-8 emulator written in Python with Pygame. It runs original CHIP-8
programs in a 640×320 window (amber on black), with keyboard input, a beep,
and debugging tools (trace, pause, step, reset).

Team: Zulhijja Zavurbekova, Fariza Mavlododova.

## Installation

Requirements: **Python 3.10+** (we use `match`/`case`) and **Pygame**.

```
pip install pygame
```

## How to run

From the project folder:

```
python main.py roms/ibm_logo.ch8              # open a ROM in the window
python main.py roms/games/br8kout.ch8         # play a game
python main.py roms/ibm_logo.ch8 --trace      # print every instruction
python main.py roms/ibm_logo.ch8 --paused     # start paused, step with N
python main.py roms/ibm_logo.ch8 --ipf 12     # instructions per frame (default 11)
python main.py roms/ibm_logo.ch8 --text --cycles 1000   # no window: print screen as text
```

To load a different ROM, pass its path as the first argument.

## Keyboard

CHIP-8 keypad → computer keyboard:

```
CHIP-8 keypad      Computer keyboard
 1  2  3  C          1  2  3  4
 4  5  6  D          Q  W  E  R
 7  8  9  E          A  S  D  F
 A  0  B  F          Z  X  C  V
```

Debugging controls:

| Key         | Action |
|-------------|--------|
| `P`         | Pause / resume |
| `N`         | Step: run exactly one instruction (while paused) and print it |
| `Backspace` | Reset: restart the machine and reload the ROM |
| `Esc`       | Quit |

While paused, no instructions run and the timers do not count down.
If the CPU hits an unknown opcode, the emulator pauses instead of crashing.

## Trace mode

`--trace` prints one line per executed instruction:

```
PC=204 OP=8018 I=000 | V0=19 V1=14 V2=00 ... VE=00 VF=00
```

`PC` is the address of the instruction, `OP` the opcode, followed by the
index register and all 16 registers *before* the instruction runs.

## CHIP-8 architecture (short)

| Part | Size | In our code |
|------|------|-------------|
| Memory | 4096 bytes | `Chip8.memory` (`bytearray`) |
| Registers V0–VF | 16 × 8-bit | `Chip8.V` (`bytearray`, values 0–255) |
| Index register I | 12-bit address | `Chip8.I` |
| Program counter | starts at 0x200 | `Chip8.PC` |
| Stack | 16 return addresses | `Chip8.stack` (list) |
| Delay / sound timer | 8-bit, −1 per frame (60 Hz) | `delay_timer`, `sound_timer` |
| Display | 64 × 32 pixels, on/off | `Chip8.display[y][x]` |
| Keypad | 16 keys | `Chip8.keys` |

Memory layout: `0x000–0x1FF` was the original interpreter's area; the font
(0–F, 5 bytes each) is stored at `0x050–0x09F`; programs are loaded at `0x200`.

Each frame (1/60 s) the console: reads the keyboard → runs up to 11
instructions (fetch → decode → execute) → decreases the timers once → draws
the screen → turns the beep on/off.

## Project structure

```
main.py            entry point: command line, main loop (window or text mode)
chip8.py           the machine: state + CPU (fetch, decode, execute, all opcodes)
constants.py       sizes, addresses, font, colours, timing
display.py         Pygame window: draws each pixel as a 10x10 square
input_handler.py   keyboard → CHIP-8 keypad mapping + debug shortcuts
audio.py           beep while the sound timer > 0
debugger.py        pause / step / reset
tests/             automated tests + variant test program listing
roms/              test ROMs (Timendus suite) and roms/games/ (CHIP-8 Archive)
docs/screenshots/  screenshots of the test results
```

The CPU (`chip8.py`) has no graphics/sound/keyboard code; the console files
only read and write its state.

## Implemented instructions

All 35 standard CHIP-8 instructions plus our variant instruction:

| Opcode | Meaning |
|--------|---------|
| 00E0 | clear screen |
| 00EE | return from subroutine |
| 1NNN | jump to NNN |
| 2NNN | call subroutine at NNN |
| 3XNN / 4XNN | skip if VX == NN / != NN |
| 5XY0 / 9XY0 | skip if VX == VY / != VY |
| 6XNN | VX = NN |
| 7XNN | VX += NN (no carry flag) |
| 8XY0 | VX = VY |
| 8XY1 / 2 / 3 | VX \|= VY, &= VY, ^= VY (VF = 0) |
| 8XY4 | VX += VY, VF = carry |
| 8XY5 | VX −= VY, VF = 1 if no borrow |
| 8XY6 | VX = VY >> 1, VF = bit shifted out |
| 8XY7 | VX = VY − VX, VF = 1 if no borrow |
| **8XY8** | **Team A variant: VX = low byte of VX×VY, VF = high byte** |
| 8XYE | VX = VY << 1, VF = bit shifted out |
| ANNN | I = NNN |
| BNNN | jump to NNN + V0 |
| CXNN | VX = random & NN |
| DXYN | draw 8×N sprite from memory[I] at (VX, VY) with XOR; VF = collision |
| EX9E / EXA1 | skip if key VX is pressed / not pressed |
| FX07 / FX15 / FX18 | VX = delay timer / delay timer = VX / sound timer = VX |
| FX0A | wait until a key is pressed and released, VX = key |
| FX1E | I += VX |
| FX29 | I = address of font character VX |
| FX33 | BCD of VX into memory[I], [I+1], [I+2] |
| FX55 / FX65 | store / load V0..VX at memory[I]; I += X + 1 |

**Variant (quirks):** we follow the original COSMAC VIP CHIP-8:
8XY1/2/3 reset VF; shifts use VY; FX55/FX65 increase I; BNNN uses V0;
DXYN waits for the next frame ("display wait") and clips sprites at the
screen edges (the start position wraps around).

**Variant instruction test program:** `roms/variant_8xy8.ch8`, listing with
every opcode explained in `tests/variant_8xy8_program.txt`. It computes
25 × 20 = 500 = 0x01F4 and shows **244** (low byte) and **001** (high byte).

## Tests

Automated tests (62 tests, standard library `unittest`):

```
python -m unittest discover -s tests -v
```

Test ROM results (screenshots in `docs/screenshots/`):

| Test ROM | Result |
|----------|--------|
| IBM logo | ✅ correct logo |
| Timendus corax+ | ✅ all opcodes ✓ |
| Timendus flags | ✅ all ✓ (happy, carry, other) |
| Timendus quirks (CHIP-8 mode) | ✅ VF reset, memory, display wait, clipping, shifting, jumping all ✓ |
| Timendus keypad | ✅ EX9E, EXA1 and FX0A ("ALL GOOD") |
| Variant 8XY8 | ✅ shows 244 / 001 |

## Tested games (CHIP-8 Archive, `roms/games/`)

Automated check: each game was run in the emulator with simulated key
presses and the screen was saved and inspected
(`docs/screenshots/games_*.png`). "Keys" lists only keys whose effect was
seen in that check. **Hands-on playing by a person is still to be done**
and recorded in the last column.

| Game | Launches | Graphics | Keys verified | Sound | Observed | Played by hand |
|------|----------|----------|---------------|-------|----------|----------------|
| Br8kout | yes | yes | A / D move paddle (game reads keys 7 and 9) | not used by game | ball breaks bricks (collision works); paddle wraps around screen edge | to do |
| Flight Runner | yes | yes | W moves ship up | not used in test run | tunnel scrolls | to do |
| Super Pong | yes | yes | E starts match | not used in test run | match, score and game-over screens | to do |
| Cave Explorer | yes | yes | E advances story | not used in test run | story screens advance | to do |
| down8 | yes | yes | W starts | yes: sets sound timer (FX18) during play | instructions screen and game start | to do |
| Dino Run | yes | yes | W restarts after game over | not used in test run | ground and score draw; game-over waits for W | to do |

Some sprites flicker slightly: games erase and redraw sprites with XOR, and
with the original "display wait" behaviour this is visible — real CHIP-8
hardware flickered too.
