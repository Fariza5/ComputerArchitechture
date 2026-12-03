
from chip8 import Chip8

machine = Chip8()

# Load the built-in font
machine.load_font()

# Check the font
print("First font byte:", hex(machine.memory[0x050]))
print("Last font byte:", hex(machine.memory[0x09F]))

print("Machine initialized successfully!")
print("Memory:", len(machine.memory))
print("PC:", hex(machine.PC))
