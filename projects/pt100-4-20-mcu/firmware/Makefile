# make        firmware (arm-none-eabi-gcc, no libc needed)
# make emu    build/fw.bin on an emulated Cortex-M0+ with peripheral models
# make test   core/ against a model of the ADC and the sensor wiring, on the host
CROSS  ?= arm-none-eabi-
CORE   := core/app.c core/ads1220.c core/nv.c core/pt100.c
WARN   := -std=c11 -Wall -Wextra -Wdouble-promotion -Wfloat-conversion
ARM    := -mcpu=cortex-m0plus -mthumb -ffreestanding -Os -g -ffunction-sections -fdata-sections
B      := build

all: $(B)/fw.bin

$(B)/fw.elf: $(CORE) port/main.c port/startup.c port/py32f002a.ld $(wildcard core/*.h port/*.h) | $(B)
	$(CROSS)gcc $(ARM) $(WARN) -Icore -Iport -isystem vendor -T port/py32f002a.ld -nostdlib \
	  -Wl,--gc-sections,-Map=$(B)/fw.map,--no-warn-rwx-segments $(CORE) port/main.c port/startup.c -lgcc -o $@
	$(CROSS)size $@

$(B)/fw.bin: $(B)/fw.elf
	$(CROSS)objcopy -O binary $< $@

test: | $(B)
	$(CC) $(WARN) -g -fsanitize=address,undefined -fno-sanitize-recover=all -Icore $(CORE) \
	  test/test_app.c -lm -o $(B)/test_app
	./$(B)/test_app

# the built image on an emulated core (needs uv): checks port/ as well
emu: $(B)/fw.bin
	uv run --quiet test/emu.py

$(B):
	mkdir -p $@

clean:
	rm -rf $(B)

.PHONY: all test emu clean
