from constants import FONTSET
class Chip8:

    def __init__(self):
        # 4096 bytes of memory
        self.memory = bytearray(4096)

        # 16 registers: V0 to VF
        self.V = bytearray(16)

        # Index register
        self.I = 0

        # Program counter
        self.PC = 0x200

        # Stack
        self.stack = []

        # Timers
        self.delay_timer = 0
        self.sound_timer = 0

        # Display: 32 rows x 64 columns
        self.display = [
            [0 for _ in range(64)]
            for _ in range(32)
        ]

        # Keyboard: 16 keys
        self.keys = bytearray(16)

    def load_font(self):
        for i, value in enumerate(FONTSET):
            self.memory[0x050 + i] = value

    
    def load_rom(self, filename):
        with open(filename, "rb") as file:
            rom = file.read()

        start_address = 0x200

        if start_address + len(rom) > len(self.memory):
            raise ValueError("ROM is too large for CHIP-8 memory")

        for i, byte in enumerate(rom):
            self.memory[start_address + i] = byte
