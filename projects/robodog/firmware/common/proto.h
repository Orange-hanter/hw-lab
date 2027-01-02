/* CAN protocol between the brain and the joint boards. Classic CAN 2.0A, 1 Mbit/s, 8-byte frames,
 * MIT mini-cheetah style packing: one frame carries the whole impedance command.
 *
 *   0x000        emergency stop, every node, no data
 *   0x100 + id   command: q 16, dq 12, kp 12, kd 12, tau 12 bits
 *   0x200 + id   reply to every command: q 16, dq 12, tau 12, temperature 8, fault 8, foot 6, state 2 bits
 *   0x300 + id   service: byte 0 = svc_t, bytes 4..7 = float argument, little-endian
 *
 * id = 0..7 = joint number in gait.h. Eight commands and eight replies at 250 Hz load the bus by about
 * 54 % (docs/calculations.md).
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define CAN_ID_STOP     0x000u
#define CAN_ID_CMD      0x100u
#define CAN_ID_REPLY    0x200u
#define CAN_ID_SERVICE  0x300u

#define P_MAX   6.4f        /* rad */
#define V_MAX_J 40.0f       /* rad/s */
#define KP_MAX  100.0f      /* N*m/rad */
#define KD_MAX  3.0f        /* N*m*s/rad */
#define T_MAX   5.0f        /* N*m */

typedef enum {
    SVC_ENABLE = 1,         /* leave IDLE; refused while a fault is latched */
    SVC_DISABLE = 2,
    SVC_CLEAR = 3,          /* clear latched faults */
    SVC_ZERO = 4,           /* the joint is now at angle <arg> */
    SVC_CALIBRATE = 5,      /* find encoder direction and electrical offset, the leg must be free */
    SVC_SAVE = 6,
    SVC_FOOT = 7,           /* the foot hangs free: take its light as the level at no load */
} svc_t;

typedef struct { float q, dq, kp, kd, tau; } can_cmd_t;
typedef struct { float q, dq, tau, temp; uint8_t fault, state, foot; } can_reply_t;    /* foot: see foot_code() */

void cmd_pack(const can_cmd_t *c, uint8_t d[8]);
void cmd_unpack(const uint8_t d[8], can_cmd_t *c);
void reply_pack(const can_reply_t *r, uint8_t d[8]);
void reply_unpack(const uint8_t d[8], can_reply_t *r);
float foot_travel(uint8_t foot);        /* m, -1 = not known */
