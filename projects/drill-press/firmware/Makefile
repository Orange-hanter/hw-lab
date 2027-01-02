# make test    control core on the host against a model of the motor, with sanitizers
# make uf2     firmware for the Raspberry Pi Pico; needs PICO_SDK_PATH, cmake and arm-none-eabi-gcc with newlib
STRICT := -std=c11 -Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion
SAN    := -g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all
CORE   := core/press.c core/sense.c core/ui.c
B      := build

test: params | $(B)
	for f in $(CORE); do $(CC) $(STRICT) $(SAN) -Icore -c $$f -o $(B)/$$(basename $$f .c).o || exit 1; done
	$(CC) -std=c11 -Wall -Wextra -Werror $(SAN) -Icore test/test_press.c $(B)/press.o $(B)/sense.o $(B)/ui.o -lm -o $(B)/test_press
	./$(B)/test_press

params:
	python3 gen_params.py --check

uf2: params
	cmake -S pico -B $(B)/pico -DCMAKE_BUILD_TYPE=Release
	cmake --build $(B)/pico -j 4

$(B):
	mkdir -p $@

clean:
	rm -rf $(B)

.PHONY: test params uf2 clean
