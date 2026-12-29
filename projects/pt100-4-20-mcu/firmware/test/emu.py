# /// script
# dependencies = ["unicorn>=2.1"]
# ///
"""Run the real build/fw.bin on an emulated Cortex-M0+ with models of the peripherals it uses.

    make && uv run test/emu.py

Covers port/ (what test_app.c cannot): vector table, start-up, pin bit-banging against an ADS1220
that decodes SCLK edges, TIM1 dithering, UART, watchdog feeding, flash programming from RAM.
The peripheral models follow the CMSIS header and the vendor HAL, not silicon.
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_PRIMASK, UC_ARM_REG_SP,
                               UC_CPU_ARM_CORTEX_M0)

GPIOA, GPIOB, GPIOF = 0x50000000, 0x50000400, 0x50001400
TIM1, USART, IWDG, RCC, FLASH_R = 0x40012C00, 0x40013800, 0x40003000, 0x40021000, 0x40022000
FLASH, RETURN = 0x08000000, 0x1FFF0E00
TICK_US = 128                                  # TIM1 update period: 1024 / 8 MHz
fails = []


def check(what, got, want, tol=0):
    if abs(got - want) > tol:
        fails.append(f"FAIL {what}: got {got}, want {want} +- {tol}")


def iec(t):
    r = 1 + 3.9083e-3 * t - 5.775e-7 * t * t
    return 100 * (t < 0 and r - 4.183e-12 * (t - 100) * t ** 3 or r)


class Adc:
    """ADS1220 pins and commands; ideal sensor wiring (the wiring is test_app.c's job)."""

    def __init__(self):
        self.ohms, self.reg, self.code = 100.0, bytearray(4), 0
        self.cs = self.sclk = self.din = 1
        self.dout, self.drdy, self.done_at = 1, 1, None
        self.rx, self.tx, self.frames = [], [], []

    def pins(self, now, cs, sclk, din):
        if self.cs and not cs:
            self.bits, self.frame, self.out = 0, [], []
        if not cs and not self.cs and sclk != self.sclk:
            if sclk:                                    # rising: DOUT changes, DRDY goes back high
                self.drdy = 1
                i = self.bits
                byte = self.out[i // 8] if i // 8 < len(self.out) else 0
                self.dout = byte >> (7 - i % 8) & 1
            else:                                       # falling: DIN is latched
                if self.bits % 8 == 0:
                    self.frame.append(0)
                self.frame[-1] = self.frame[-1] << 1 | din
                self.bits += 1
                if self.bits == 8:
                    self.command(now, self.frame[0])
        if cs and not self.cs:
            if self.bits % 8:
                fails.append(f"FAIL SPI frame of {self.bits} bits")
            if self.frame and self.frame[0] == 0x43 and len(self.frame) == 5:
                self.reg[:] = bytes(self.frame[1:])
            self.frames.append(bytes(self.frame))
        self.cs, self.sclk, self.din = cs, sclk, din

    def command(self, now, c):
        if c == 0x06:
            self.reg[:] = bytes(4)
            self.done_at = None
        elif c == 0x08:
            self.done_at = now + 55_000
        elif c == 0x10:
            self.out = [0, *struct.pack(">i", self.code)[1:]]
        elif c == 0x23:
            self.out = [0, *self.reg]
        elif c != 0x43:
            fails.append(f"FAIL unknown ADC command {c:#x}")

    def run(self, now):
        if self.done_at is not None and now >= self.done_at:
            self.done_at, self.drdy = None, 0
            if self.reg[1] & 2:
                self.code = int(31.25 / 0.03125) << 10
            elif self.reg[0] >> 4 == 12:
                self.code = int(1.65 / 4 / 2.048 * 2 ** 23)
            else:
                self.code = round(self.ohms / 412.5 * 2 ** 23)


class Chip:
    def __init__(self, image):
        self.flash = bytearray(image.ljust(0x5000, b"\xff"))
        self.adc, self.now, self.tx, self.resets = Adc(), 0, "", 0
        self.boot()

    def boot(self):
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M0)
        for base, size in ((FLASH, 0x8000), (0x20000000, 0x1000), (0x1FFF0000, 0x1000),
                           (0x40000000, 0x30000), (0x50000000, 0x2000), (0xE000E000, 0x1000)):
            u.mem_map(base, size)
        u.mem_write(FLASH, bytes(self.flash))
        u.mem_write(0x20000000, b"\xa5" * 0xC00)                    # RAM is not zero at power-up
        u.mem_write(0x1FFF0F04, struct.pack("<I", 0x1234))
        u.mem_write(0x1FFF0F30, struct.pack("<5I", *range(0x01020304, 0x01020309)))
        for g in (GPIOA, GPIOB, GPIOF):
            u.mem_write(g, struct.pack("<I", 0xEBFFFFFF if g == GPIOA else 0xFFFFFFFF))
        self.odr, self.fed, self.dog, self.pending, self.keys = {GPIOB: 0}, self.now, False, None, []
        self.ccr, self.primask_writes = [], 0
        u.hook_add(UC_HOOK_MEM_WRITE, self.write, begin=0x40000000, end=0x50001FFF)
        u.hook_add(UC_HOOK_MEM_READ, self.read, begin=0x40000000, end=0x50001FFF)
        u.hook_add(UC_HOOK_MEM_WRITE, self.flash_write, begin=FLASH, end=FLASH + 0x7FFF)
        for i in range(0, 0x4F00, 2):
            if self.flash[i:i + 2] == b"\x30\xbf":
                u.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=FLASH + i, end=FLASH + i)
        sp, reset = struct.unpack("<II", self.flash[:8])
        check("initial SP", sp, 0x20000C00)
        u.reg_write(UC_ARM_REG_SP, sp)
        self.pc = reset
        self.next_ms = self.now + 1000

    # ---------------------------------------------------- registers
    def reg(self, addr):
        return struct.unpack("<I", self.u.mem_read(addr, 4))[0]

    def write(self, u, _t, addr, _size, v, _d):
        v &= 0xFFFFFFFF
        base, off = addr & ~0x3FF, addr & 0x3FF
        if base == GPIOB and off in (0x18, 0x28):
            o = self.odr[GPIOB]
            self.odr[GPIOB] = o = (o | v & 0xFFFF) & ~(v >> 16) if off == 0x18 else o & ~v
            if self.reg(GPIOB) & 0x3F == 0b010101:              # PB0..2 are outputs
                self.adc.pins(self.now, o >> 2 & 1, o >> 1 & 1, o & 1)
        elif addr == TIM1 + 0x3C:
            self.ccr.append(v)
        elif addr == USART + 4:
            self.tx += chr(v)
        elif addr == IWDG:
            if v == 0xCCCC:
                self.dog, self.fed = True, self.now
            elif v == 0xAAAA:
                self.fed = self.now
        elif addr == FLASH_R + 8:
            self.keys.append(v)

    def read(self, u, _t, addr, _size, _v, _d):
        if addr == GPIOA + 0x10:
            u.mem_write(addr, struct.pack("<I", self.adc.dout << 7 | self.adc.drdy << 4))
        elif addr == USART:
            u.mem_write(addr, struct.pack("<I", 0xC0 | (0x20 if self.rx is not None else 0)))
        elif addr == USART + 4:
            u.mem_write(addr, struct.pack("<I", self.rx or 0))
            self.rx = None
        elif addr == FLASH_R + 0x10:
            self.flash_done()
            u.mem_write(addr, bytes(4))

    rx = None

    # ---------------------------------------------------- flash: erase / program one page
    def flash_write(self, u, _t, addr, size, v, _d):
        cr, off = self.reg(FLASH_R + 0x14), addr - FLASH
        if self.keys[-2:] != [0x45670123, 0xCDEF89AB] or u.reg_read(UC_ARM_REG_PC) < 0x20000000:
            fails.append(f"FAIL flash write to {addr:#x} locked or from flash code")
        if off < 0x4F00 or size != 4:
            fails.append(f"FAIL flash write to {addr:#x}, size {size}")
        if cr & 2:
            self.pending = ("erase", off & ~0x7F)
        elif cr & 1:
            if self.pending is None:
                self.pending = ("program", off & ~0x7F, {})
            self.pending[2][off] = v & 0xFFFFFFFF
            if len(self.pending[2]) == 32 and not cr & 1 << 19:
                fails.append("FAIL PGSTRT not set before the last word")
        else:
            fails.append("FAIL flash write without PER or PG")

    def flash_done(self):
        if not self.pending:
            return
        page = self.pending[1]
        if self.pending[0] == "erase":
            self.flash[page:page + 128] = b"\xff" * 128
        else:
            check("words in a page", len(self.pending[2]), 32)
            for off, v in self.pending[2].items():
                old = struct.unpack("<I", self.flash[off:off + 4])[0]
                self.flash[off:off + 4] = struct.pack("<I", old & v)
        self.pending = None
        self.u.mem_write(FLASH + page, bytes(self.flash[page:page + 128]))

    # ---------------------------------------------------- execution
    def irq(self, n):
        ctx = self.u.context_save()
        self.u.reg_write(UC_ARM_REG_LR, RETURN | 1)
        self.u.emu_start(struct.unpack("<I", self.flash[n * 4:n * 4 + 4])[0], RETURN)
        self.u.context_restore(ctx)

    def run(self, seconds):
        end = self.now + seconds * 1e6
        while self.now < end:
            self.u.emu_start(self.pc | 1, 0xFFFFFFFE)                # up to the next WFI
            self.pc = self.u.reg_read(UC_ARM_REG_PC) + 2
            if self.u.reg_read(UC_ARM_REG_PRIMASK):
                fails.append("FAIL sleeping with interrupts off")
            self.now += TICK_US
            self.adc.run(self.now)
            if self.reg(TIM1) & 1:
                self.irq(16 + 13)
            if self.now >= self.next_ms:
                self.next_ms += 1000
                self.irq(15)
            if self.dog and self.now - self.fed > 900_000:
                fails.append("FAIL watchdog not fed for 0.9 s")
                return

    def say(self, line):
        self.tx = ""
        for ch in line + "\r\n":
            self.rx = ord(ch)
            self.irq(16 + 27)
            self.run(0.001)
        self.run(0.4 if line == "save" else 0.05)                  # save holds 12 mA for 0.2 s
        return self.tx

    def ma(self):
        """Mean of the PWM output, nominal output stage."""
        self.ccr.clear()
        self.run(0.2)
        return sum(self.ccr) / len(self.ccr) / 1024 * 25.1004


def main():
    c = Chip((Path(__file__).resolve().parents[1] / "build" / "fw.bin").read_bytes())
    c.run(0.05)
    check("TIM1 ARR", c.reg(TIM1 + 0x2C), 1023)
    check("TIM1 CH3 PWM mode 1 + preload", c.reg(TIM1 + 0x1C), 0x68)
    check("TIM1 CC3E, MOE", c.reg(TIM1 + 0x20) << 16 | c.reg(TIM1 + 0x44), 0x100 << 16 | 0x8000)
    check("PA0 alternate function 13", (c.reg(GPIOA) & 3) << 4 | c.reg(GPIOA + 0x20) & 15, 0x2D)
    check("PA13/PA14 still SWD", c.reg(GPIOA) >> 26 & 15, 0b1010)
    check("PF0/PF1 alternate function 8", (c.reg(GPIOF) & 15) << 8 | c.reg(GPIOF + 0x20) & 0xFF, 0xA88)
    check("UART divider", c.reg(USART + 8), 833)
    check("HSI 8 MHz + factory trim", c.reg(RCC + 4) & 0xFFFF, 0x3234)
    check("watchdog on, 1 s", c.dog * 10000 + c.reg(IWDG + 4) * 10 + (c.reg(IWDG + 8) == 1024), 10031)
    c.run(1)
    check("blank chip: alarm current", c.ma(), 3.5, 0.002)
    if "OK" not in c.say("accept") or "OK" not in c.say("range -50 150") or "OK" not in c.say("save"):
        fails.append(f"FAIL commands: {c.tx!r}")
    first = bytes(c.flash[0x4F00:0x4F80])
    check("calibration page written", first[:4] == b"10TP", True)
    c.adc.ohms = iec(37.5)
    c.run(1.5)
    check("current at 37.5 C", c.ma(), 11.0, 0.002)
    c.say("range 0 100")
    c.say("save")
    check("second copy goes to the other page", c.flash[0x4F80:0x4F84] == b"10TP", True)
    check("first copy untouched", bytes(c.flash[0x4F00:0x4F80]) == first, True)
    c.boot()                                                        # power cycle
    c.run(1.5)
    check("after a power cycle", c.ma(), 10.0, 0.002)
    line = c.say("stat")
    if " T=37.5" not in line or " TB=31.250" not in line or " F=0\r\nOK" not in line:
        fails.append(f"FAIL stat: {line!r}")
    if c.say("x" * 60) or "OK" not in c.say("stat"):
        fails.append(f"FAIL overlong line: {c.tx!r}")
    print("\n".join(fails) or f"ok, {c.now / 1e6:.1f} s emulated")
    return bool(fails)


if __name__ == "__main__":
    sys.exit(main())
