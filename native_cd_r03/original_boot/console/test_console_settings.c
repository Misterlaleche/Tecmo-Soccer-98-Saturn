#include <stdio.h>
#include <string.h>
#include "twc_console.h"

static unsigned checks, failures;
static const char *name;
#define CHECK(x) do { ++checks; if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", name, __LINE__, #x); ++failures; return; \
} } while (0)

static const unsigned char golden[20] = {
    0x54,0x57,0x43,0x4f,1,8,0,0,1,1,1,1,1,1,0,0,0x4c,0xd4,0x5f,0xcd
};

/* Re-sign malformed content to distinguish semantic rejection from a bad
 * checksum. The known packet above independently fixes the wire encoding. */
static void resign(unsigned char p[20])
{
    unsigned hash = 2166136261u, i;
    for (i = 0; i < 16; ++i) hash = (hash ^ p[i]) * 16777619u;
    p[16] = (unsigned char)(hash >> 24); p[17] = (unsigned char)(hash >> 16);
    p[18] = (unsigned char)(hash >> 8); p[19] = (unsigned char)hash;
}

static void defaults_and_known_packet(void)
{
    TwcConsolePreferences p, got;
    unsigned char packet[20];
    memset(&p, 0x7f, sizeof(p)); memset(packet, 0x5a, sizeof(packet));
    twc_console_defaults(&p);
    CHECK(sizeof(p) == 10);
    CHECK(memcmp(p.config, golden + 8, 8) == 0 && p.x == 0 && p.y == 0);
    CHECK(twc_console_preferences_valid(&p) == 1);
    twc_console_encode(packet, &p);
    CHECK(memcmp(packet, golden, sizeof(packet)) == 0);
    memset(&got, 0x5a, sizeof(got));
    CHECK(twc_console_decode(&got, golden, sizeof(golden)) == 1);
    CHECK(memcmp(&got, &p, sizeof(p)) == 0);
}

static void all_field_ranges(void)
{
    static const unsigned limits[8] = {4,4,4,3,3,3,1,1};
    TwcConsolePreferences p, got;
    unsigned char packet[20];
    unsigned field, value;
    for (field = 0; field < 8; ++field) {
        for (value = 0; value < 256; ++value) {
            twc_console_defaults(&p); p.config[field] = (unsigned char)value;
            CHECK(twc_console_preferences_valid(&p) == (int)(value < limits[field]));
            memcpy(packet, golden, 20); packet[8 + field] = (unsigned char)value;
            resign(packet);
            memset(&got, 0x5a, sizeof(got));
            CHECK(twc_console_decode(&got, packet, 20) == (int)(value < limits[field]));
            if (value < limits[field]) CHECK(memcmp(&got, &p, sizeof(p)) == 0);
            else {
                unsigned char unchanged[sizeof(got)];
                memset(unchanged, 0x5a, sizeof(unchanged));
                CHECK(memcmp(&got, unchanged, sizeof(got)) == 0);
            }
        }
    }
    for (field = 0; field < 2; ++field) {
        int signed_value;
        for (signed_value = -128; signed_value <= 127; ++signed_value) {
            twc_console_defaults(&p);
            if (field) p.y = (TwcConsoleS8)signed_value; else p.x = (TwcConsoleS8)signed_value;
            CHECK(twc_console_preferences_valid(&p) == (int)(signed_value >= -16 && signed_value <= 16));
            memcpy(packet, golden, 20); packet[6 + field] = (unsigned char)signed_value;
            resign(packet); memset(&got, 0x5a, sizeof(got));
            CHECK(twc_console_decode(&got, packet, 20) == (int)(signed_value >= -16 && signed_value <= 16));
            if (signed_value >= -16 && signed_value <= 16) CHECK(memcmp(&got, &p, sizeof(p)) == 0);
        }
    }
}

static void reject_bad_packet_without_changes(void)
{
    TwcConsolePreferences p, before;
    unsigned char packet[20];
    unsigned i;
    twc_console_defaults(&before); before.x = -16; before.y = 16;
    for (i = 0; i < 20; ++i) {
        memcpy(packet, golden, 20); packet[i] ^= 0x80; p = before;
        CHECK(twc_console_decode(&p, packet, 20) == 0);
        CHECK(memcmp(&p, &before, sizeof(p)) == 0);
    }
    for (i = 0; i < 6; ++i) {
        memcpy(packet, golden, 20); ++packet[i]; resign(packet); p = before;
        CHECK(twc_console_decode(&p, packet, 20) == 0);
        CHECK(memcmp(&p, &before, sizeof(p)) == 0);
    }
    for (i = 0; i <= 21; ++i) {
        if (i == 20) continue;
        p = before;
        CHECK(twc_console_decode(&p, golden, i) == 0);
        CHECK(memcmp(&p, &before, sizeof(p)) == 0);
    }
    p = before;
    CHECK(twc_console_decode(&p, NULL, 20) == 0);
    CHECK(twc_console_decode(NULL, golden, 20) == 0);
    CHECK(memcmp(&p, &before, sizeof(p)) == 0);
    CHECK(twc_console_preferences_valid(NULL) == 0);
    twc_console_defaults(NULL);
}

static void encode_boundaries_and_invalid_input(void)
{
    TwcConsolePreferences p, got;
    struct { unsigned char before, packet[20], after; } b;
    unsigned char untouched[20];
    memset(&b, 0x5a, sizeof(b)); memset(untouched, 0x5a, sizeof(untouched));
    twc_console_defaults(&p); p.x = -16; p.y = 16;
    p.config[0] = p.config[1] = p.config[2] = 3;
    p.config[3] = p.config[4] = p.config[5] = 2;
    twc_console_encode(b.packet, &p);
    CHECK(b.before == 0x5a && b.after == 0x5a);
    CHECK(b.packet[6] == 0xf0 && b.packet[7] == 0x10);
    CHECK(twc_console_decode(&got, b.packet, 20) == 1);
    CHECK(memcmp(&got, &p, sizeof(p)) == 0);
    memset(b.packet, 0x5a, sizeof(b.packet)); p.config[6] = 1;
    twc_console_encode(b.packet, &p);
    CHECK(memcmp(b.packet, untouched, sizeof(untouched)) == 0);
    twc_console_encode(b.packet, NULL); twc_console_encode(NULL, &p);
    CHECK(memcmp(b.packet, untouched, sizeof(untouched)) == 0);
}

int main(void)
{
#define RUN(test) do { name = #test; test(); } while (0)
    RUN(defaults_and_known_packet); RUN(all_field_ranges);
    RUN(reject_bad_packet_without_changes); RUN(encode_boundaries_and_invalid_input);
    printf("console settings: %u checks, %u/4 cases passed\n", checks, 4 - failures);
    return failures ? 1 : 0;
}
