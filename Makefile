CFLAGS ?= -O2 -Wall
build/dualsense-sender: src/dualsense-sender.c
	mkdir -p build && $(CC) $(CFLAGS) -o $@ $<
clean:
	rm -rf build
.PHONY: clean
