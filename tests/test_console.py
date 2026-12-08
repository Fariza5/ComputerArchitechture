"""Automated tests for the Week 2 console parts that do not need a
window: frame timing, keypad mapping, sound wave, pause/step/reset.

Run from the project folder with:
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

import pygame  # noqa: E402

from audio import Beeper  # noqa: E402
from chip8 import Chip8  # noqa: E402
from debugger import Debugger  # noqa: E402
from input_handler import (  # noqa: E402
    ACTION_PAUSE, ACTION_QUIT, ACTION_RESET, ACTION_STEP, KEY_MAP, handle_event,
)

ROMS_DIR = os.path.join(PROJECT_DIR, "roms")


def machine_with_program(*opcodes):
    machine = Chip8()
    for i, opcode in enumerate(opcodes):
        machine.memory[0x200 + 2 * i] = opcode >> 8
        machine.memory[0x201 + 2 * i] = opcode & 0xFF
    return machine


class TestFrameTiming(unittest.TestCase):
    def test_frame_runs_n_instructions_and_ticks_timers_once(self):
        # 7001 (V0 += 1) twenty times, then loop.
        machine = machine_with_program(*([0x7001] * 20))
        machine.delay_timer = 10
        machine.sound_timer = 10
        machine.run_frame(11)
        self.assertEqual(machine.V[0], 11)          # 11 instructions ran
        self.assertEqual(machine.delay_timer, 9)    # but timers only -1
        self.assertEqual(machine.sound_timer, 9)

    def test_draw_ends_the_frame(self):
        # display-wait quirk: nothing after DXYN runs in the same frame
        machine = machine_with_program(0x7001, 0xD001, 0x7001)
        machine.run_frame(11)
        self.assertEqual(machine.V[0], 1)
        self.assertEqual(machine.PC, 0x204)


class TestKeypadMapping(unittest.TestCase):
    EXPECTED = {
        "1": 0x1, "2": 0x2, "3": 0x3, "4": 0xC,
        "q": 0x4, "w": 0x5, "e": 0x6, "r": 0xD,
        "a": 0x7, "s": 0x8, "d": 0x9, "f": 0xE,
        "z": 0xA, "x": 0x0, "c": 0xB, "v": 0xF,
    }

    def test_full_mapping(self):
        for computer_key, chip8_key in self.EXPECTED.items():
            with self.subTest(key=computer_key):
                self.assertEqual(KEY_MAP[pygame.key.key_code(computer_key)], chip8_key)
        self.assertEqual(sorted(KEY_MAP.values()), list(range(16)))

    def test_press_and_release(self):
        keys = bytearray(16)
        key_x = pygame.key.key_code("x")
        handle_event(pygame.event.Event(pygame.KEYDOWN, key=key_x), keys)
        self.assertEqual(keys[0x0], 1)
        handle_event(pygame.event.Event(pygame.KEYUP, key=key_x), keys)
        self.assertEqual(keys[0x0], 0)

    def test_control_keys(self):
        keys = bytearray(16)
        for key, action in [(pygame.K_p, ACTION_PAUSE), (pygame.K_n, ACTION_STEP),
                            (pygame.K_BACKSPACE, ACTION_RESET), (pygame.K_ESCAPE, ACTION_QUIT)]:
            event = pygame.event.Event(pygame.KEYDOWN, key=key)
            self.assertEqual(handle_event(event, keys), action)
        self.assertEqual(keys, bytearray(16))  # no keypad key was touched
        self.assertEqual(handle_event(pygame.event.Event(pygame.QUIT), keys), ACTION_QUIT)


class TestSound(unittest.TestCase):
    def test_square_wave_mono_and_stereo(self):
        mono = Beeper.make_square_wave(44100, 1)
        stereo = Beeper.make_square_wave(44100, 2)
        self.assertEqual(len(stereo), 2 * len(mono))
        self.assertEqual(stereo[0], stereo[1])      # left == right
        self.assertGreater(mono[0], 0)              # starts high...
        self.assertLess(mono[100 - 1], 0)           # ...then goes low

    def test_beep_follows_sound_timer(self):
        beeper = Beeper.__new__(Beeper)  # without opening the sound card

        class FakeSound:
            def __init__(self):
                self.plays = 0
                self.stops = 0

            def play(self, loops):
                self.plays += 1

            def stop(self):
                self.stops += 1

        beeper.sound = FakeSound()
        beeper.playing = False
        machine = Chip8()
        machine.sound_timer = 2
        for _ in range(4):
            beeper.update(machine.sound_timer > 0)
            machine.tick_timers()
        self.assertEqual(beeper.sound.plays, 1)  # started once
        self.assertEqual(beeper.sound.stops, 1)  # stopped once at zero
        self.assertFalse(beeper.playing)


class TestDebugControls(unittest.TestCase):
    def setUp(self):
        self.machine = Chip8()
        self.machine.load_rom(os.path.join(ROMS_DIR, "ibm_logo.ch8"))
        self.debugger = Debugger(self.machine)

    def test_pause_stops_execution_and_timers(self):
        self.debugger.handle(ACTION_PAUSE)
        self.machine.delay_timer = 5
        self.debugger.run_frame(11)
        self.assertEqual(self.machine.PC, 0x200)
        self.assertEqual(self.machine.delay_timer, 5)
        self.debugger.handle(ACTION_PAUSE)  # resume
        self.debugger.run_frame(11)
        self.assertNotEqual(self.machine.PC, 0x200)

    def test_step_runs_exactly_one_instruction(self):
        self.debugger.handle(ACTION_PAUSE)
        self.debugger.handle(ACTION_STEP)
        self.assertEqual(self.machine.PC, 0x202)
        self.debugger.handle(ACTION_STEP)
        self.assertEqual(self.machine.PC, 0x204)
        self.assertEqual(self.machine.I, 0x22A)  # A22A was executed

    def test_step_ignored_while_running(self):
        self.debugger.handle(ACTION_STEP)
        self.assertEqual(self.machine.PC, 0x200)

    def test_reset_reloads_rom(self):
        for _ in range(50):
            self.debugger.run_frame(11)
        self.machine.memory[0x200] = 0  # damage the program
        self.debugger.handle(ACTION_RESET)
        self.assertEqual(self.machine.PC, 0x200)
        self.assertEqual(self.machine.memory[0x200], 0x00)
        self.assertEqual(self.machine.memory[0x201], 0xE0)  # 00E0 is back
        self.assertEqual(self.machine.memory[0x202], 0xA2)
        self.assertTrue(all(p == 0 for row in self.machine.display for p in row))

    def test_cpu_error_pauses_instead_of_crashing(self):
        self.machine.memory[0x200] = 0xFF
        self.machine.memory[0x201] = 0xFF  # unknown opcode
        self.debugger.run_frame(11)
        self.assertTrue(self.debugger.paused)


if __name__ == "__main__":
    unittest.main()
