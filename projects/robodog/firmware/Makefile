# make test    joint/ and brain/ cores on the host, with sanitizers
# The AT32M412 and ESP32-S3 ports are not written yet, see docs/roadmap.md
STRICT := -std=c11 -Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion
SAN    := -g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all
INC    := -Icommon -Ijoint/core -Ibrain/core
CORE   := joint/core/joint.c joint/core/foc.c joint/core/foot.c common/proto.c brain/core/gait.c brain/core/power.c
B      := build

test: params | $(B)
	for f in $(CORE); do $(CC) $(STRICT) $(SAN) $(INC) -c $$f -o $(B)/$$(basename $$f .c).o || exit 1; done
	$(CC) -std=c11 -Wall -Wextra -Werror $(SAN) $(INC) joint/test/test_joint.c $(B)/joint.o $(B)/foc.o $(B)/foot.o $(B)/proto.o -lm -o $(B)/test_joint
	$(CC) -std=c11 -Wall -Wextra -Werror $(SAN) $(INC) brain/test/test_gait.c $(B)/gait.o -lm -o $(B)/test_gait
	$(CC) -std=gnu11 -Wall -Wextra -Werror $(SAN) $(INC) brain/test/test_power.c $(B)/power.o -lm -o $(B)/test_power
	./$(B)/test_joint
	./$(B)/test_gait
	./$(B)/test_power

params:
	python3 gen_params.py --check

$(B):
	mkdir -p $@

clean:
	rm -rf $(B)

.PHONY: test params clean
