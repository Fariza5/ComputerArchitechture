"""The CHIP-8 machine: its state (memory, registers, ...) and its CPU.

This file contains NO graphics, keyboard or sound code. It only changes
numbers in memory/registers/display. Other files read that state and show it.

CHIP-8 variant: we follow the ORIGINAL COSMAC VIP behaviour wherever
interpreters disagree ("quirks"):
  - 8XY1/8XY2/8XY3 reset VF to 0.
  - 8XY6/8XYE shift VY (not VX) and store the result in VX.
  - FX55/FX65 increase I by X + 1.
  - BNNN jumps to NNN + V0.
  - DXYN clips sprites at the screen edges (no wrap-around).
"""

import os
import random

from constants import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    FONT_CHAR_SIZE,
    FONT_START_ADDRESS,
    FONTSET,
    MAX_ROM_SIZE,
    MEMORY_SIZE,
    NUM_KEYS,
    NUM_REGISTERS,
    PROGRAM_START_ADDRESS,
    STACK_SIZE,
)


class Chip8Error(Exception):
    """Raised when the emulated program does something impossible
    (unknown opcode, PC running off the end of memory, ...)."""


class Chip8:

    def __init__(self, trace=False):
        # When trace is True, every executed instruction is printed.
        self.trace = trace
        # Path of the last loaded ROM (so reset can reload it later).
        self.rom_path = None
        self.reset()

    # ------------------------------------------------------------------
    # Machine state
    # ------------------------------------------------------------------
    def reset(self):
        """Put the machine in its power-on state."""
        # 4096 bytes of memory. bytearray only accepts values 0-255,
        # so every cell is automatically a valid byte.
        self.memory = bytearray(MEMORY_SIZE)

        # 16 general-purpose 8-bit registers V0..VF.
        # bytearray raises ValueError if we ever store 256 or -1 by
        # mistake, which helps us catch bugs (we must use & 0xFF).
        self.V = bytearray(NUM_REGISTERS)

        # Index register: holds a memory address (12 bits are used).
        self.I = 0

        # Program counter: address of the NEXT instruction to fetch.
        self.PC = PROGRAM_START_ADDRESS

        # Stack of return addresses for subroutine calls (2NNN / 00EE).
        self.stack = []

        # Timers: count down to 0 at 60 Hz (handled in Week 2).
        self.delay_timer = 0
        self.sound_timer = 0

        # Display: 32 rows x 64 columns, each pixel is 0 (off) or 1 (on).
        # Access a pixel with self.display[y][x].
        self.display = [
            [0 for _ in range(DISPLAY_WIDTH)]
            for _ in range(DISPLAY_HEIGHT)
        ]

        # Keypad: 16 keys, 1 = pressed, 0 = released.
        self.keys = bytearray(NUM_KEYS)

        # Used by FX0A: the key we saw pressed and are waiting to be released.
        self.key_being_waited_for = None

        self.load_font()

    def load_font(self):
        """Copy the built-in hex font (0-F) into memory at 0x050."""
        for i, value in enumerate(FONTSET):
            self.memory[FONT_START_ADDRESS + i] = value

    def load_rom(self, filename):
        """Load a CHIP-8 program into memory starting at 0x200."""
        if not os.path.isfile(filename):
            raise FileNotFoundError(f"ROM file not found: {filename}")

        with open(filename, "rb") as file:
            rom = file.read()

        if len(rom) == 0:
            raise ValueError(f"ROM file is empty: {filename}")
        if len(rom) > MAX_ROM_SIZE:
            raise ValueError(
                f"ROM is too large: {len(rom)} bytes "
                f"(maximum is {MAX_ROM_SIZE} bytes)"
            )

        for i, byte in enumerate(rom):
            self.memory[PROGRAM_START_ADDRESS + i] = byte

        self.rom_path = filename

    # ------------------------------------------------------------------
    # Fetch - decode - execute
    # ------------------------------------------------------------------
    def fetch(self):
        """Read the 2-byte instruction at PC and move PC to the next one."""
        if self.PC > MEMORY_SIZE - 2:
            raise Chip8Error(f"PC out of memory: {self.PC:#05x}")

        # An opcode is 2 bytes, stored big-endian (high byte first).
        # Example: memory[PC] = 0xA2, memory[PC+1] = 0x2A
        #   0xA2 << 8        = 0xA200
        #   0xA200 | 0x2A    = 0xA22A
        opcode = (self.memory[self.PC] << 8) | self.memory[self.PC + 1]
        self.PC += 2
        return opcode

    @staticmethod
    def decode(opcode):
        """Split an opcode into its parts. Example opcode 0xD123:

            nibbles:  D    1    2    3
            kind = D      (which instruction family)
            x    = 1      (a register number)
            y    = 2      (a register number)
            n    = 3      (4-bit number)
            nn   = 0x23   (8-bit number,  lowest 2 nibbles)
            nnn  = 0x123  (12-bit address, lowest 3 nibbles)
        """
        kind = (opcode & 0xF000) >> 12
        x = (opcode & 0x0F00) >> 8
        y = (opcode & 0x00F0) >> 4
        n = opcode & 0x000F
        nn = opcode & 0x00FF
        nnn = opcode & 0x0FFF
        return kind, x, y, n, nn, nnn

    def execute(self, opcode):
        """Run one already-fetched instruction."""
        kind, x, y, n, nn, nnn = self.decode(opcode)

        # First switch on the first hex digit ("kind"). Some kinds
        # (0, 8, E, F) contain several instructions, so a second
        # match looks at the last digit(s).
        match kind:
            case 0x0:
                if opcode == 0x00E0:
                    self.op_00E0_clear_screen()
                elif opcode == 0x00EE:
                    self.op_00EE_return()
                else:
                    self.unknown_opcode(opcode)
            case 0x1:
                self.op_1NNN_jump(nnn)
            case 0x2:
                self.op_2NNN_call(nnn)
            case 0x3:
                self.op_3XNN_skip_if_equal(x, nn)
            case 0x4:
                self.op_4XNN_skip_if_not_equal(x, nn)
            case 0x5:
                if n == 0:
                    self.op_5XY0_skip_if_registers_equal(x, y)
                else:
                    self.unknown_opcode(opcode)
            case 0x6:
                self.op_6XNN_set_register(x, nn)
            case 0x7:
                self.op_7XNN_add_to_register(x, nn)
            case 0x8:
                self.execute_arithmetic(opcode, x, y, n)
            case 0x9:
                if n == 0:
                    self.op_9XY0_skip_if_registers_not_equal(x, y)
                else:
                    self.unknown_opcode(opcode)
            case 0xA:
                self.op_ANNN_set_index(nnn)
            case 0xB:
                self.op_BNNN_jump_with_offset(nnn)
            case 0xC:
                self.op_CXNN_random(x, nn)
            case 0xD:
                self.op_DXYN_draw(x, y, n)
            case 0xE:
                if nn == 0x9E:
                    self.op_EX9E_skip_if_key_pressed(x)
                elif nn == 0xA1:
                    self.op_EXA1_skip_if_key_not_pressed(x)
                else:
                    self.unknown_opcode(opcode)
            case 0xF:
                self.execute_misc(opcode, x, nn)

    def execute_arithmetic(self, opcode, x, y, n):
        """8XYN: register-to-register instructions, chosen by the last digit."""
        match n:
            case 0x0:
                self.V[x] = self.V[y]
            case 0x1:
                self.op_8XY1_or(x, y)
            case 0x2:
                self.op_8XY2_and(x, y)
            case 0x3:
                self.op_8XY3_xor(x, y)
            case 0x4:
                self.op_8XY4_add(x, y)
            case 0x5:
                self.op_8XY5_subtract(x, y)
            case 0x6:
                self.op_8XY6_shift_right(x, y)
            case 0x7:
                self.op_8XY7_subtract_reversed(x, y)
            case 0x8:
                self.op_8XY8_multiply(x, y)
            case 0xE:
                self.op_8XYE_shift_left(x, y)
            case _:
                self.unknown_opcode(opcode)

    def execute_misc(self, opcode, x, nn):
        """FXNN: timers, keyboard wait, index register and memory."""
        match nn:
            case 0x07:
                self.V[x] = self.delay_timer
            case 0x0A:
                self.op_FX0A_wait_for_key(x)
            case 0x15:
                self.delay_timer = self.V[x]
            case 0x18:
                self.sound_timer = self.V[x]
            case 0x1E:
                # Keep I inside the 12-bit address space.
                self.I = (self.I + self.V[x]) & 0xFFF
            case 0x29:
                self.op_FX29_font_character(x)
            case 0x33:
                self.op_FX33_bcd(x)
            case 0x55:
                self.op_FX55_store_registers(x)
            case 0x65:
                self.op_FX65_load_registers(x)
            case _:
                self.unknown_opcode(opcode)

    def cycle(self):
        """One full CPU step: fetch, (trace), decode + execute.
        Returns the executed opcode."""
        instruction_address = self.PC
        opcode = self.fetch()
        if self.trace:
            print(self.trace_line(instruction_address, opcode))
        self.execute(opcode)
        return opcode

    def run_frame(self, instructions_per_frame):
        """Everything the machine does in ONE frame (1/60 s):
        run a few instructions, then decrease the timers ONCE.

        "Display wait" quirk (original COSMAC VIP): after a DXYN draw the
        real machine waited for the next screen refresh, so we end the
        frame early right after a draw instruction.
        """
        for _ in range(instructions_per_frame):
            opcode = self.cycle()
            if opcode & 0xF000 == 0xD000:
                break
        self.tick_timers()

    def restart(self):
        """Reset the machine and load the same ROM again."""
        self.reset()
        if self.rom_path is not None:
            self.load_rom(self.rom_path)

    def unknown_opcode(self, opcode):
        raise Chip8Error(
            f"Unknown opcode {opcode:04X} at address {self.PC - 2:03X}"
        )

    # ------------------------------------------------------------------
    # Instructions
    # ------------------------------------------------------------------
    def op_00E0_clear_screen(self):
        for row in self.display:
            for x in range(DISPLAY_WIDTH):
                row[x] = 0

    def op_00EE_return(self):
        if not self.stack:
            raise Chip8Error("Stack underflow: 00EE with an empty stack")
        self.PC = self.stack.pop()

    def op_1NNN_jump(self, nnn):
        self.PC = nnn

    def op_2NNN_call(self, nnn):
        if len(self.stack) >= STACK_SIZE:
            raise Chip8Error("Stack overflow: too many nested calls")
        # PC already points to the instruction AFTER the call
        # (fetch added 2), which is exactly where 00EE must return to.
        self.stack.append(self.PC)
        self.PC = nnn

    # Skips: "skip the next instruction" = PC += 2, because every
    # instruction is 2 bytes long.
    def op_3XNN_skip_if_equal(self, x, nn):
        if self.V[x] == nn:
            self.PC += 2

    def op_4XNN_skip_if_not_equal(self, x, nn):
        if self.V[x] != nn:
            self.PC += 2

    def op_5XY0_skip_if_registers_equal(self, x, y):
        if self.V[x] == self.V[y]:
            self.PC += 2

    def op_9XY0_skip_if_registers_not_equal(self, x, y):
        if self.V[x] != self.V[y]:
            self.PC += 2

    def op_6XNN_set_register(self, x, nn):
        self.V[x] = nn

    def op_7XNN_add_to_register(self, x, nn):
        # & 0xFF keeps only the low 8 bits: 0xFF + 0x02 = 0x101 -> 0x01.
        # 7XNN does NOT change VF (no carry flag), unlike 8XY4.
        self.V[x] = (self.V[x] + nn) & 0xFF

    # ---- 8XYN arithmetic ----
    # Rule for every instruction that sets a flag: compute the result
    # and the flag FIRST, write VX, and write VF LAST. Then, if X is F,
    # the flag wins (this is what the Timendus "flags" test checks).

    def op_8XY1_or(self, x, y):
        self.V[x] = self.V[x] | self.V[y]
        self.V[0xF] = 0  # original COSMAC VIP quirk

    def op_8XY2_and(self, x, y):
        self.V[x] = self.V[x] & self.V[y]
        self.V[0xF] = 0  # original COSMAC VIP quirk

    def op_8XY3_xor(self, x, y):
        self.V[x] = self.V[x] ^ self.V[y]
        self.V[0xF] = 0  # original COSMAC VIP quirk

    def op_8XY4_add(self, x, y):
        total = self.V[x] + self.V[y]
        carry = 1 if total > 0xFF else 0
        self.V[x] = total & 0xFF
        self.V[0xF] = carry

    def op_8XY5_subtract(self, x, y):
        # VF = 1 means "NO borrow" (VX was big enough).
        no_borrow = 1 if self.V[x] >= self.V[y] else 0
        self.V[x] = (self.V[x] - self.V[y]) & 0xFF
        self.V[0xF] = no_borrow

    def op_8XY6_shift_right(self, x, y):
        # Original quirk: shift VY and store the result in VX.
        shifted_out_bit = self.V[y] & 0x01
        self.V[x] = self.V[y] >> 1
        self.V[0xF] = shifted_out_bit

    def op_8XY7_subtract_reversed(self, x, y):
        no_borrow = 1 if self.V[y] >= self.V[x] else 0
        self.V[x] = (self.V[y] - self.V[x]) & 0xFF
        self.V[0xF] = no_borrow

    def op_8XY8_multiply(self, x, y):
        """TEAM A VARIANT INSTRUCTION.
        VX = low byte of VX * VY, VF = high byte.
        Example: 25 * 20 = 500 = 0x01F4 -> VX = 0xF4, VF = 0x01.
        The largest product is 255 * 255 = 0xFE01, so it always fits
        in 16 bits = two bytes.
        """
        product = self.V[x] * self.V[y]
        low_byte = product & 0xFF
        high_byte = (product >> 8) & 0xFF
        self.V[x] = low_byte
        self.V[0xF] = high_byte  # written last, like every other flag

    def op_8XYE_shift_left(self, x, y):
        shifted_out_bit = (self.V[y] >> 7) & 0x01
        self.V[x] = (self.V[y] << 1) & 0xFF
        self.V[0xF] = shifted_out_bit

    # ---- Index register, jumps with offset, random ----
    def op_ANNN_set_index(self, nnn):
        self.I = nnn

    def op_BNNN_jump_with_offset(self, nnn):
        self.PC = (nnn + self.V[0]) & 0xFFF  # original quirk: always V0

    def op_CXNN_random(self, x, nn):
        self.V[x] = random.randint(0, 0xFF) & nn

    # ---- Keyboard ----
    def op_EX9E_skip_if_key_pressed(self, x):
        key = self.V[x] & 0xF  # only 16 keys exist
        if self.keys[key]:
            self.PC += 2

    def op_EXA1_skip_if_key_not_pressed(self, x):
        key = self.V[x] & 0xF
        if not self.keys[key]:
            self.PC += 2

    def op_FX0A_wait_for_key(self, x):
        """Block until a key is pressed AND released, then VX = that key.

        "Blocking" is done by moving PC back 2, so the same FX0A
        instruction runs again next cycle. The rest of the emulator
        (timers, window, input) keeps running in the meantime.
        """
        if self.key_being_waited_for is None:
            for key in range(len(self.keys)):
                if self.keys[key]:
                    self.key_being_waited_for = key
                    break
            self.PC -= 2  # still waiting
        elif self.keys[self.key_being_waited_for]:
            self.PC -= 2  # pressed but not released yet
        else:
            self.V[x] = self.key_being_waited_for
            self.key_being_waited_for = None

    # ---- Font, BCD, memory ----
    def op_FX29_font_character(self, x):
        digit = self.V[x] & 0xF
        self.I = FONT_START_ADDRESS + digit * FONT_CHAR_SIZE

    def op_FX33_bcd(self, x):
        """Store the 3 decimal digits of VX at I, I+1, I+2.
        Example: VX = 234 -> memory = 2, 3, 4."""
        value = self.V[x]
        self.memory[self.I] = value // 100
        self.memory[self.I + 1] = (value // 10) % 10
        self.memory[self.I + 2] = value % 10

    def op_FX55_store_registers(self, x):
        for i in range(x + 1):  # V0 up to and INCLUDING VX
            self.memory[self.I + i] = self.V[i]
        self.I = (self.I + x + 1) & 0xFFF  # original quirk

    def op_FX65_load_registers(self, x):
        for i in range(x + 1):
            self.V[i] = self.memory[self.I + i]
        self.I = (self.I + x + 1) & 0xFFF  # original quirk

    # ---- Timers (called once per FRAME by the console, not per instruction) ----
    def tick_timers(self):
        if self.delay_timer > 0:
            self.delay_timer -= 1
        if self.sound_timer > 0:
            self.sound_timer -= 1

    def op_DXYN_draw(self, x, y, n):
        """Draw an 8-pixel-wide, n-row-tall sprite from memory[I]
        at position (VX, VY).

        - Pixels are XORed onto the screen (drawing twice erases).
        - VF = 1 if any pixel that was ON got turned OFF (collision).
        - The START position wraps around the screen (VX % 64), but a
          sprite that runs over the right/bottom edge is cut off.
        """
        start_x = self.V[x] % DISPLAY_WIDTH
        start_y = self.V[y] % DISPLAY_HEIGHT
        self.V[0xF] = 0

        for row in range(n):
            screen_y = start_y + row
            if screen_y >= DISPLAY_HEIGHT:
                break  # bottom edge: clip the rest of the sprite

            sprite_byte = self.memory[self.I + row]

            for bit in range(8):
                screen_x = start_x + bit
                if screen_x >= DISPLAY_WIDTH:
                    break  # right edge: clip the rest of this row

                # Bit 7 is the leftmost pixel, bit 0 the rightmost.
                sprite_pixel = (sprite_byte >> (7 - bit)) & 1
                if sprite_pixel == 0:
                    continue  # XOR with 0 changes nothing

                if self.display[screen_y][screen_x] == 1:
                    self.V[0xF] = 1  # an ON pixel is about to be erased
                self.display[screen_y][screen_x] ^= 1

    # ------------------------------------------------------------------
    # Debug helpers
    # ------------------------------------------------------------------
    def trace_line(self, address, opcode):
        """One readable line describing the machine before an instruction."""
        registers = " ".join(f"V{i:X}={value:02X}" for i, value in enumerate(self.V))
        return f"PC={address:03X} OP={opcode:04X} I={self.I:03X} | {registers}"

    def display_to_text(self, on="#", off="."):
        """Return the display as text: one line per row."""
        return "\n".join(
            "".join(on if pixel else off for pixel in row)
            for row in self.display
        )
