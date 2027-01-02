# DIY DI-8CH firmware (ATmega328P)
# Requires: avra, avrdude

MCU      = atmega328p
ASM      = di_modbus.asm
HEX      = di_modbus.hex
PORT    ?= /dev/ttyUSB0
BAUD    ?= 115200
PROGRAMMER ?= arduino
AVRA    ?= avra
AVRA_INC ?= /usr/share/avra

.PHONY: all clean flash test

all: $(HEX)

$(HEX): $(ASM)
	$(AVRA) -I $(AVRA_INC) -fI $(ASM)
	@# avra emits di_modbus.hex next to the .asm

test: $(HEX)
	python3 test_modbus.py $(HEX)

flash: $(HEX)
	avrdude -c $(PROGRAMMER) -p m328p -P $(PORT) -b $(BAUD) -U flash:w:$(HEX):i

clean:
	rm -f *.hex *.obj *.eep.hex *.cof *.obj
