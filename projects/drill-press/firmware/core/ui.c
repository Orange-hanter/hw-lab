#include <math.h>
#include <stdio.h>
#include <string.h>
#include "font.h"
#include "press.h"

static int lost;
int ui_lost_characters(void) { return lost; }

static const uint8_t *glyph(uint16_t code)
{
    int lo = 0, hi = N_GLYPHS - 1;
    while (lo <= hi) {
        int m = (lo + hi) / 2;
        if (FONT[m].code == code) return FONT[m].col;
        if (FONT[m].code < code) lo = m + 1; else hi = m - 1;
    }
    lost++;
    return FONT[0].col;
}

static uint16_t next(const char **s)               /* UTF-8, two bytes at most */
{
    uint8_t c = (uint8_t)*(*s)++;
    if (c < 0x80) return c;
    uint16_t v = (uint16_t)((c & 0x1f) << 6);
    if (**s) v = (uint16_t)(v | ((uint8_t)*(*s)++ & 0x3f));
    return v;
}

static void text(uint8_t fb[8][128], int x, int page, const char *s, int size, bool inverse)
{
    while (*s) {
        if (x + 5 * size > 128) { lost++; return; }
        const uint8_t *g = glyph(next(&s));
        for (int c = 0; c < 6 * size && x + c < 128; c++) {
            uint32_t bits = c / size < 5 ? g[c / size] : 0, big = 0;
            for (int y = 0; y < 7 * size; y++) big |= ((bits >> (y / size)) & 1u) << y;
            if (inverse) big ^= (1u << (8 * size)) - 1u;
            for (int k = 0; k < size && page + k < 8; k++) fb[page + k][x + c] = (uint8_t)(big >> (8 * k));
        }
        x += 6 * size;
    }
}

static const char *const MODE[N_MODES] = {"СВЕРЛО", "МЕТЧИК", "РУЧНОЙ"};
static const char *const FAULT[N_FAULTS][2] = {
    {"", ""}, {"АВАРИЙНЫЙ СТОП", "ОТПУСТИТЕ ГРИБОК"}, {"НАПРЯЖЕНИЕ >27 В", "СТОП - СБРОС"}, {"НАПРЯЖЕНИЕ УПАЛО", "БЛОК ПИТАНИЯ?"}, {"ТОК ВЫШЕ 32 А", "ЗАМЫКАНИЕ?"},
    {"ТОК БЕЗ КОМАНДЫ", "МОСТ ПРОБИТ?"}, {"МОТОР ПЕРЕГРЕТ", "ОСТУДИТЬ, СТОП"}, {"МОСТ ПЕРЕГРЕТ", "ОСТУДИТЬ, СТОП"}, {"ДАТЧИК ОБОРВАН", "ТЕРМОДАТЧИК, 5 В?"}, {"НЕТ ДАТЧИКА ОБОРОТОВ", "КОЛЬЦО, МУФТА?"},
    {"ШПИНДЕЛЬ ЗАКЛИНИЛО", "ПОДНЯТЬ, СТОП"}, {"ОБОРОТЫ ВЫШЕ НОРМЫ", "СТОП - СБРОС"}, {"НЕ ТОРМОЗИТ", "РЕЛЕ, РЕЗИСТОР?"}};
static const char *const END[N_ENDS] = {"", "ОСТАНОВЛЕН", "КОЖУХ ОТКРЫТ", "ГЛУБИНА ДОСТИГНУТА", "РЕЗЬБА ГОТОВА"};

static void line(uint8_t fb[8][128], int page, const char *name, const char *value, bool on)
{
    text(fb, 0, page, on ? ">" : " ", 1, false);
    text(fb, 6, page, name, 1, false);
    text(fb, 66, page, value, 1, on);
}

static void tenths(char *b, size_t n, float v)
{
    int t = (int)lrintf(v * 10.0f), a = t < 0 ? -t : t;
    (void)snprintf(b, n, "%s%d,%d", t < 0 ? "-" : "", a / 10 % 1000, a % 10);
}

void ui_draw(const press_t *p, uint8_t fb[8][128])
{
    char a[24], b[64];
    const settings_t *s = &p->set;
    memset(fb, 0, 8 * 128);
    if (p->state == ST_FAULT) {
        text(fb, 0, 0, "АВАРИЯ", 2, true);
        text(fb, 0, 3, FAULT[p->fault][0], 1, false);
        text(fb, 0, 5, FAULT[p->fault][1], 1, false);
        return;
    }
    if (p->state == ST_LOCKED) {
        text(fb, 0, 0, "СТОП", 2, false);
        text(fb, 0, 3, "ОТПУСТИТЕ КНОПКИ", 1, false);
        text(fb, 0, 4, "И АВАРИЙНЫЙ ГРИБОК", 1, false);
        return;
    }
    if (p->state == ST_SPINNING || p->state == ST_STOPPING) {
        (void)snprintf(a, sizeof a, "%4d", (int)lrintf(p->rpm / 10.0f) * 10 % 10000);
        text(fb, 0, 0, a, 2, false);
        (void)snprintf(b, sizeof b, "ИЗ %d", (int)lrintf(p->rpm_target));
        text(fb, 54, 0, b, 1, false);
        text(fb, 54, 1, p->state == ST_STOPPING ? "ТОРМОЗ" : p->dir < 0 ? "ОБ/МИН НАЗАД" : "ОБ/МИН", 1, false);
        tenths(a, sizeof a, p->depth);
        text(fb, 0, 3, a, 2, false);
        text(fb, 72, 3, "ММ", 1, false);
        if (s->depth_stop > 0.0f) {
            tenths(a, sizeof a, s->depth_stop);
            (void)snprintf(b, sizeof b, "ДО %s", a);
            text(fb, 72, 4, b, 1, false);
        }
        int bar = (int)(127.0f * fminf(1.0f, p->i_lim > 1.0f ? p->i_ref / p->i_lim : 0.0f));      /* load against the limit */
        for (int x = 0; x < 128; x++) fb[6][x] = x == 127 || x <= bar ? 0x3c : 0x24;
        tenths(a, sizeof a, p->torque);
        (void)snprintf(b, sizeof b, "%s Н*М  СТУП.%s%s", a, p->gear < 0 ? "-" : p->gear ? "2" : "1", p->hot ? " ЖАР" : "");
        text(fb, 0, 7, b, 1, false);
        return;
    }
    (void)snprintf(b, sizeof b, "%d ОБ", (int)lrintf(press_rpm(s)));
    text(fb, 0, 0, b, 2, false);
    (void)snprintf(b, sizeof b, "СТ.%d", press_gear_hint(s));
    text(fb, 104, 0, b, 1, true);
    line(fb, 2, "РЕЖИМ", MODE[s->mode], p->field == F_MODE);
    if (s->mode == MODE_DRILL) {
        line(fb, 3, "МАТЕРИАЛ", MATERIALS[s->material].name, p->field == F_MATERIAL);
        tenths(a, sizeof a, s->diameter);
        (void)snprintf(b, sizeof b, "Ø%s%s", a, press_drill_too_big(s) ? " МАКС" : "");
        line(fb, 4, "СВЕРЛО", b, p->field == F_DIAMETER);
    } else if (s->mode == MODE_TAP) {
        line(fb, 3, "РЕЗЬБА", TAPS[s->tap].name, p->field == F_TAP);
    } else {
        (void)snprintf(b, sizeof b, "%d", (int)lrintf(s->rpm_manual));
        line(fb, 3, "ОБОРОТЫ", b, p->field == F_RPM);
        line(fb, 4, "ВРАЩЕНИЕ", s->reverse ? "НАЗАД" : "ВПЕРЕД", p->field == F_DIR);
    }
    tenths(a, sizeof a, s->depth_stop);
    line(fb, 5, "ГЛУБИНА", s->depth_stop > 0.0f ? a : "НЕТ", p->field == F_DEPTH);
    line(fb, 6, "СВЕТ", s->light ? "ДА" : "НЕТ", p->field == F_LIGHT);
    tenths(a, sizeof a, p->depth);
    (void)snprintf(b, sizeof b, "ПОЛОЖЕНИЕ %s", a);
    text(fb, 0, 7, !p->guard_ok ? "ЗАКРОЙТЕ КОЖУХ" : p->end != END_NONE ? END[p->end] : b, 1, !p->guard_ok);
}
