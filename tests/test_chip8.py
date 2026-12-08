"""Automated tests for the CHIP-8 CPU.

Run from the project folder with:
    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

# Make the project folder importable when running from tests/.
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

from chip8 import Chip8, Chip8Error  # noqa: E402
from constants import FONT_START_ADDRESS, FONTSET, MAX_ROM_SIZE  # noqa: E402

ROMS_DIR = os.path.join(PROJECT_DIR, "roms")


def machine_with_program(*opcodes):
    """Create a machine with the given 16-bit opcodes placed at 0x200."""
    machine = Chip8()
    address = 0x200
    for opcode in opcodes:
        machine.memory[address] = opcode >> 8
        machine.memory[address + 1] = opcode & 0xFF
        address += 2
    return machine


class TestMachineState(unittest.TestCase):
    def test_initial_state(self):
        machine = Chip8()
        self.assertEqual(len(machine.memory), 4096)
        self.assertEqual(len(machine.V), 16)
        self.assertEqual(machine.PC, 0x200)
        self.assertEqual(machine.I, 0)
        self.assertEqual(machine.stack, [])
        self.assertEqual(machine.delay_timer, 0)
        self.assertEqual(machine.sound_timer, 0)
        self.assertEqual(len(machine.display), 32)
        self.assertEqual(len(machine.display[0]), 64)
        self.assertEqual(len(machine.keys), 16)

    def test_font_loaded_at_0x050(self):
        machine = Chip8()
        end = FONT_START_ADDRESS + len(FONTSET)
        self.assertEqual(list(machine.memory[FONT_START_ADDRESS:end]), FONTSET)
        self.assertEqual(machine.memory[0x050], 0xF0)  # first byte of "0"
        self.assertEqual(machine.memory[0x09F], 0x80)  # last byte of "F"

    def test_registers_reject_values_outside_a_byte(self):
        machine = Chip8()
        with self.assertRaises(ValueError):
            machine.V[0] = 256

    def test_reset_clears_state(self):
        machine = Chip8()
        machine.V[3] = 7
        machine.PC = 0x300
        machine.display[0][0] = 1
        machine.reset()
        self.assertEqual(machine.V[3], 0)
        self.assertEqual(machine.PC, 0x200)
        self.assertEqual(machine.display[0][0], 0)
        self.assertEqual(machine.memory[0x050], 0xF0)  # font is back


class TestRomLoading(unittest.TestCase):
    def write_temp_rom(self, data):
        handle, path = tempfile.mkstemp(suffix=".ch8")
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        self.addCleanup(os.remove, path)
        return path

    def test_rom_loaded_at_0x200(self):
        path = self.write_temp_rom(bytes([0x12, 0x34, 0x56]))
        machine = Chip8()
        machine.load_rom(path)
        self.assertEqual(list(machine.memory[0x200:0x203]), [0x12, 0x34, 0x56])
        self.assertEqual(machine.rom_path, path)

    def test_missing_rom(self):
        with self.assertRaises(FileNotFoundError):
            Chip8().load_rom("does/not/exist.ch8")

    def test_empty_rom(self):
        path = self.write_temp_rom(b"")
        with self.assertRaises(ValueError):
            Chip8().load_rom(path)

    def test_largest_allowed_rom(self):
        path = self.write_temp_rom(bytes([0xAB]) * MAX_ROM_SIZE)
        machine = Chip8()
        machine.load_rom(path)
        self.assertEqual(machine.memory[0xFFF], 0xAB)

    def test_too_large_rom(self):
        path = self.write_temp_rom(bytes(MAX_ROM_SIZE + 1))
        with self.assertRaises(ValueError):
            Chip8().load_rom(path)


class TestFetchDecode(unittest.TestCase):
    def test_fetch_combines_two_bytes_and_advances_pc(self):
        machine = machine_with_program(0xA22A)
        self.assertEqual(machine.fetch(), 0xA22A)
        self.assertEqual(machine.PC, 0x202)

    def test_fetch_past_end_of_memory(self):
        machine = Chip8()
        machine.PC = 0xFFF
        with self.assertRaises(Chip8Error):
            machine.fetch()

    def test_decode(self):
        kind, x, y, n, nn, nnn = Chip8.decode(0xD123)
        self.assertEqual((kind, x, y, n, nn, nnn), (0xD, 0x1, 0x2, 0x3, 0x23, 0x123))

    def test_unknown_opcode(self):
        machine = machine_with_program(0xFFFF)
        with self.assertRaises(Chip8Error):
            machine.cycle()


class TestInstructions(unittest.TestCase):
    def test_00E0_clear_screen(self):
        machine = machine_with_program(0x00E0)
        machine.display[5][10] = 1
        machine.cycle()
        self.assertTrue(all(pixel == 0 for row in machine.display for pixel in row))

    def test_1NNN_jump(self):
        machine = machine_with_program(0x1ABC)
        machine.cycle()
        self.assertEqual(machine.PC, 0xABC)

    def test_6XNN_set_register(self):
        machine = machine_with_program(0x6A42)
        machine.cycle()
        self.assertEqual(machine.V[0xA], 0x42)

    def test_7XNN_add(self):
        machine = machine_with_program(0x6105, 0x7103)
        machine.cycle()
        machine.cycle()
        self.assertEqual(machine.V[1], 0x08)

    def test_7XNN_wraps_and_does_not_touch_vf(self):
        machine = machine_with_program(0x61FF, 0x7102)
        machine.cycle()
        machine.cycle()
        self.assertEqual(machine.V[1], 0x01)
        self.assertEqual(machine.V[0xF], 0)

    def test_ANNN_set_index(self):
        machine = machine_with_program(0xA123)
        machine.cycle()
        self.assertEqual(machine.I, 0x123)


class TestFlowControl(unittest.TestCase):
    def test_call_and_return(self):
        # 200: call 0x300 ; 300: return
        machine = machine_with_program(0x2300)
        machine.memory[0x300] = 0x00
        machine.memory[0x301] = 0xEE
        machine.cycle()
        self.assertEqual(machine.PC, 0x300)
        self.assertEqual(machine.stack, [0x202])
        machine.cycle()
        self.assertEqual(machine.PC, 0x202)
        self.assertEqual(machine.stack, [])

    def test_return_with_empty_stack(self):
        machine = machine_with_program(0x00EE)
        with self.assertRaises(Chip8Error):
            machine.cycle()

    def test_stack_overflow(self):
        machine = machine_with_program(0x2200)  # calls itself forever
        for _ in range(16):
            machine.cycle()
        with self.assertRaises(Chip8Error):
            machine.cycle()

    def test_skips(self):
        cases = [
            (0x3005, 5, 0, True), (0x3005, 4, 0, False),   # 3XNN
            (0x4005, 4, 0, True), (0x4005, 5, 0, False),   # 4XNN
            (0x5010, 7, 7, True), (0x5010, 7, 8, False),   # 5XY0
            (0x9010, 7, 8, True), (0x9010, 7, 7, False),   # 9XY0
        ]
        for opcode, v0, v1, should_skip in cases:
            with self.subTest(opcode=hex(opcode), v0=v0, v1=v1):
                machine = machine_with_program(opcode)
                machine.V[0] = v0
                machine.V[1] = v1
                machine.cycle()
                self.assertEqual(machine.PC, 0x204 if should_skip else 0x202)

    def test_BNNN_jump_with_v0_offset(self):
        machine = machine_with_program(0xB300)
        machine.V[0] = 0x10
        machine.cycle()
        self.assertEqual(machine.PC, 0x310)


class TestArithmetic(unittest.TestCase):
    def run_8xy(self, last_digit, vx, vy):
        """Run 801N with V0 = vx, V1 = vy; return (V0, VF)."""
        machine = machine_with_program(0x8010 | last_digit)
        machine.V[0] = vx
        machine.V[1] = vy
        machine.V[0xF] = 0x55  # garbage, must be overwritten when needed
        machine.cycle()
        return machine.V[0], machine.V[0xF]

    def test_8XY0_copy(self):
        self.assertEqual(self.run_8xy(0x0, 1, 9)[0], 9)

    def test_logic_ops_reset_vf(self):
        self.assertEqual(self.run_8xy(0x1, 0b1100, 0b1010), (0b1110, 0))
        self.assertEqual(self.run_8xy(0x2, 0b1100, 0b1010), (0b1000, 0))
        self.assertEqual(self.run_8xy(0x3, 0b1100, 0b1010), (0b0110, 0))

    def test_8XY4_add_carry(self):
        self.assertEqual(self.run_8xy(0x4, 200, 100), (44, 1))   # 300 - 256
        self.assertEqual(self.run_8xy(0x4, 10, 20), (30, 0))

    def test_8XY5_subtract_borrow(self):
        self.assertEqual(self.run_8xy(0x5, 10, 3), (7, 1))
        self.assertEqual(self.run_8xy(0x5, 3, 10), (249, 0))     # 3 - 10 + 256
        self.assertEqual(self.run_8xy(0x5, 5, 5), (0, 1))

    def test_8XY7_reverse_subtract(self):
        self.assertEqual(self.run_8xy(0x7, 3, 10), (7, 1))
        self.assertEqual(self.run_8xy(0x7, 10, 3), (249, 0))

    def test_shifts_use_vy(self):
        self.assertEqual(self.run_8xy(0x6, 0xFF, 0b101), (0b10, 1))
        self.assertEqual(self.run_8xy(0xE, 0x00, 0b10000001), (0b10, 1))
        self.assertEqual(self.run_8xy(0xE, 0x00, 0b01000000), (0b10000000, 0))

    def test_flag_written_last_when_x_is_f(self):
        # 8FE4: VF = VF + VE. The carry flag must win over the sum.
        machine = machine_with_program(0x8FE4)
        machine.V[0xF] = 200
        machine.V[0xE] = 100
        machine.cycle()
        self.assertEqual(machine.V[0xF], 1)

    def test_8XY8_multiply_variant(self):
        self.assertEqual(self.run_8xy(0x8, 25, 20), (0xF4, 0x01))   # 500
        self.assertEqual(self.run_8xy(0x8, 3, 4), (12, 0))          # small
        self.assertEqual(self.run_8xy(0x8, 255, 255), (0x01, 0xFE)) # max
        self.assertEqual(self.run_8xy(0x8, 0, 200), (0, 0))

    def test_CXNN_random_is_masked(self):
        for _ in range(50):
            machine = machine_with_program(0xC00F)
            machine.cycle()
            self.assertLessEqual(machine.V[0], 0x0F)


class TestMemoryAndTimers(unittest.TestCase):
    def test_FX1E_add_to_index(self):
        machine = machine_with_program(0xF01E)
        machine.I = 0x100
        machine.V[0] = 0x20
        machine.cycle()
        self.assertEqual(machine.I, 0x120)

    def test_FX29_font_address(self):
        machine = machine_with_program(0xF029)
        machine.V[0] = 0xA
        machine.cycle()
        self.assertEqual(machine.I, 0x050 + 0xA * 5)

    def test_FX33_bcd(self):
        machine = machine_with_program(0xF033)
        machine.V[0] = 234
        machine.I = 0x300
        machine.cycle()
        self.assertEqual(list(machine.memory[0x300:0x303]), [2, 3, 4])

    def test_FX55_and_FX65(self):
        machine = machine_with_program(0xF255, 0xF265)
        machine.V[0], machine.V[1], machine.V[2] = 7, 8, 9
        machine.I = 0x300
        machine.cycle()  # store V0..V2
        self.assertEqual(list(machine.memory[0x300:0x303]), [7, 8, 9])
        self.assertEqual(machine.I, 0x303)  # original quirk
        machine.V[0] = machine.V[1] = machine.V[2] = 0
        machine.I = 0x300
        machine.cycle()  # load V0..V2
        self.assertEqual(list(machine.V[0:3]), [7, 8, 9])
        self.assertEqual(machine.I, 0x303)

    def test_timer_instructions(self):
        machine = machine_with_program(0x6033, 0xF015, 0xF018, 0xF107)
        for _ in range(4):
            machine.cycle()
        self.assertEqual(machine.delay_timer, 0x33)
        self.assertEqual(machine.sound_timer, 0x33)
        self.assertEqual(machine.V[1], 0x33)

    def test_tick_timers_stops_at_zero(self):
        machine = Chip8()
        machine.delay_timer = 1
        machine.sound_timer = 2
        machine.tick_timers()
        machine.tick_timers()
        machine.tick_timers()
        self.assertEqual((machine.delay_timer, machine.sound_timer), (0, 0))


class TestKeyInstructions(unittest.TestCase):
    def test_EX9E_and_EXA1(self):
        for opcode, pressed, should_skip in [
            (0xE09E, True, True), (0xE09E, False, False),
            (0xE0A1, True, False), (0xE0A1, False, True),
        ]:
            with self.subTest(opcode=hex(opcode), pressed=pressed):
                machine = machine_with_program(opcode)
                machine.V[0] = 0x5
                machine.keys[0x5] = 1 if pressed else 0
                machine.cycle()
                self.assertEqual(machine.PC, 0x204 if should_skip else 0x202)

    def test_FX0A_waits_for_press_and_release(self):
        machine = machine_with_program(0xF30A)
        machine.cycle()                     # no key: keep waiting
        self.assertEqual(machine.PC, 0x200)
        machine.keys[0xB] = 1
        machine.cycle()                     # key down: still waiting
        self.assertEqual(machine.PC, 0x200)
        machine.keys[0xB] = 0
        machine.cycle()                     # key released: done
        self.assertEqual(machine.PC, 0x202)
        self.assertEqual(machine.V[3], 0xB)


class TestDraw(unittest.TestCase):
    def setUp(self):
        # Sprite: one row, 0b11000000 -> two pixels on the left.
        self.machine = Chip8()
        self.machine.memory[0x300] = 0b11000000
        self.machine.I = 0x300

    def draw_at(self, x, y, height=1):
        self.machine.V[0] = x
        self.machine.V[1] = y
        self.machine.op_DXYN_draw(0, 1, height)

    def test_draw_new_sprite(self):
        self.draw_at(10, 5)
        self.assertEqual(self.machine.display[5][10], 1)
        self.assertEqual(self.machine.display[5][11], 1)
        self.assertEqual(self.machine.display[5][12], 0)
        self.assertEqual(self.machine.V[0xF], 0)

    def test_draw_twice_erases_and_sets_collision(self):
        self.draw_at(10, 5)
        self.draw_at(10, 5)
        self.assertEqual(self.machine.display[5][10], 0)
        self.assertEqual(self.machine.display[5][11], 0)
        self.assertEqual(self.machine.V[0xF], 1)

    def test_partial_overlap(self):
        self.draw_at(10, 5)
        self.draw_at(11, 5)  # pixel 11 overlaps, pixel 12 is new
        self.assertEqual(self.machine.display[5][10], 1)
        self.assertEqual(self.machine.display[5][11], 0)
        self.assertEqual(self.machine.display[5][12], 1)
        self.assertEqual(self.machine.V[0xF], 1)

    def test_clipping_right_edge(self):
        self.draw_at(63, 0)
        self.assertEqual(self.machine.display[0][63], 1)
        self.assertEqual(self.machine.display[0][0], 0)  # no wrap-around

    def test_clipping_bottom_edge(self):
        self.machine.memory[0x301] = 0b11000000
        self.draw_at(0, 31, height=2)
        self.assertEqual(self.machine.display[31][0], 1)
        self.assertEqual(self.machine.display[0][0], 0)  # no wrap-around

    def test_start_position_wraps(self):
        self.draw_at(64 + 3, 32 + 2)  # same as (3, 2)
        self.assertEqual(self.machine.display[2][3], 1)


class TestRoms(unittest.TestCase):
    def test_ibm_logo(self):
        machine = Chip8()
        machine.load_rom(os.path.join(ROMS_DIR, "ibm_logo.ch8"))
        for _ in range(100):
            machine.cycle()
        # The program ends in an endless jump to itself (1228).
        self.assertEqual(machine.PC, 0x228)
        # Top-left corner of the "I" in IBM is at (12, 8).
        self.assertEqual(machine.display[8][12], 1)
        lit_pixels = sum(sum(row) for row in machine.display)
        self.assertGreater(lit_pixels, 0)

    def test_variant_8xy8_program(self):
        machine = Chip8()
        machine.load_rom(os.path.join(ROMS_DIR, "variant_8xy8.ch8"))
        for _ in range(200):
            machine.cycle()
        self.assertEqual(machine.PC, 0x23C)              # reached the end loop
        self.assertEqual(machine.V[0xE], 0x01)           # saved high byte
        self.assertEqual(list(machine.memory[0x300:0x303]), [2, 4, 4])
        self.assertEqual(list(machine.memory[0x303:0x306]), [0, 0, 1])

    def test_corax_and_flags_run_without_errors(self):
        # Pass/fail is shown ON SCREEN (check marks), so also look at the
        # display: python main.py roms/corax_plus.ch8 --cycles 3000
        for rom in ("corax_plus.ch8", "flags.ch8"):
            with self.subTest(rom=rom):
                machine = Chip8()
                machine.load_rom(os.path.join(ROMS_DIR, rom))
                for _ in range(5000):
                    machine.cycle()


if __name__ == "__main__":
    unittest.main()
