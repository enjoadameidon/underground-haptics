// SAxense mit Ton: Vibration wie SAxense.c (Report 0x32), dazu bei Bedarf der Lautsprecher im Controller (Report 0x36, Opus).
// Grundlage: SAxense.c von Sdore (egormanga), 2025, MPL-2.0. Aufbau von 0x36 nach matt400/controller-udp-bridge (MIT) nachgebaut.
// Eingabe je Takt (10,667 ms): 1 Byte (0 = ohne Ton, 1 = mit Ton), 64 Byte Vibration, 200 Byte Opus. Ausgabe: hidraw des Controllers.
/* This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/ */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/mman.h>
static uint32_t crc32(const uint8_t *d, size_t n) { uint32_t c = ~0xEADA2D49; while (n--) { c ^= *d++; for (int i = 0; i < 8; i++) c = (c >> 1) ^ (0xEDB88320 & -(c & 1)); } return ~c; }
static int raus(uint8_t *r, size_t n) { uint32_t c = crc32(r, n - 4); memcpy(r + n - 4, &c, 4); return write(1, r, n) == (ssize_t) n; }
static int voll(uint8_t *b, size_t n) { while (n) { ssize_t k = read(0, b, n); if (k <= 0) return 0; b += k; n -= k; } return 1; }
static void lautsprecher(uint8_t laut) {          // Weg auf den eingebauten Lautsprecher, Lautstaerke; alles andere bleibt unberuehrt
	uint8_t r[78] = {0}; r[0] = 0x31; r[2] = 0x10; r[3] = 0x80 | 0x20; r[4] = 0x80; r[8] = laut; r[10] = 0x30; r[40] = 0x02; raus(r, sizeof r);
}
int main(int argc, char **argv) {
	uint8_t e[265], r[398]; uint8_t zahl = 0; int laut = 0, rest = 0; unsigned lautstaerke = 0x64; struct timespec t;
	if (argc > 1) sscanf(argv[1], "%u", &lautstaerke);
	if (lautstaerke > 0x64) lautstaerke = 0x64;
	mlockall(MCL_CURRENT | MCL_FUTURE); clock_gettime(CLOCK_MONOTONIC, &t);
	while (voll(e, sizeof e)) {
		if (e[0] && !laut) { lautsprecher(lautstaerke); laut = 1; }
		if (e[0]) rest = 10;
		int ton = e[0] || rest > 0; if (!e[0] && rest > 0) rest--;
		memset(r, 0, sizeof r); r[0] = ton ? 0x36 : 0x32;
		r[2] = 0x11 | 0x80; r[3] = 7; r[4] = 0xFE; if (ton) memset(r + 5, 48, 5); else r[9] = 0xFF; r[10] = zahl++;
		r[11] = 0x12 | 0x80; r[12] = 64; memcpy(r + 13, e + 1, 64);
		if (ton) { r[77] = 0x13 | 0x80; r[78] = 200; memcpy(r + 79, e + 65, 200); }
		if (!raus(r, ton ? 398 : 142)) return 1;
		if (!ton && laut) { lautsprecher(0); laut = 0; }
		t.tv_nsec += 10666667; if (t.tv_nsec >= 1000000000) { t.tv_nsec -= 1000000000; t.tv_sec++; }
		struct timespec j; clock_gettime(CLOCK_MONOTONIC, &j); if (j.tv_sec - t.tv_sec > 1) t = j;
		clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
	}
	if (laut) lautsprecher(0);
	return 0;
}
