"""Debugging controls: pause, step and reset.

    P          pause / resume
    N          step: run exactly ONE instruction (only while paused)
    Backspace  reset: restart the machine and reload the ROM

While paused, nothing runs: no instructions and no timer ticks.
A step runs one instruction but does not tick the timers, because
timers belong to frames, not to instructions.
"""

from chip8 import Chip8Error
from input_handler import ACTION_PAUSE, ACTION_RESET, ACTION_STEP


class Debugger:

    def __init__(self, machine, start_paused=False):
        self.machine = machine
        self.paused = start_paused

    def handle(self, action):
        if action == ACTION_PAUSE:
            self.paused = not self.paused
            print("Paused" if self.paused else "Resumed")
        elif action == ACTION_STEP:
            self.step()
        elif action == ACTION_RESET:
            self.machine.restart()
            print("Reset: ROM reloaded")

    def step(self):
        if not self.paused:
            return  # stepping only makes sense while paused
        address = self.machine.PC
        try:
            opcode = self.machine.cycle()
        except Chip8Error as error:
            print(f"CPU error: {error}")
            return
        print(self.machine.trace_line(address, opcode))

    def run_frame(self, instructions_per_frame):
        """Run one frame unless paused. A CPU error pauses the emulator
        instead of crashing it, so the state can still be inspected."""
        if self.paused:
            return
        try:
            self.machine.run_frame(instructions_per_frame)
        except Chip8Error as error:
            print(f"CPU error: {error} -- emulator paused")
            self.paused = True
