#!/usr/bin/env python3
"""Run di_modbus.hex on a small ATmega328P model and talk Modbus RTU to it.

    python3 test_modbus.py di_modbus.hex      # the Makefile's test target assembles first

The model has only the instructions this firmware uses; an unknown opcode stops the test.
Interrupts are injected by the test: USART RX per byte, Timer0 overflow per 1 ms. UART bit
timing is not modelled.
"""
import sys

PIND, PINB, PORTB, SREG, SPL, SPH, UCSR0A, UDR0 = 0x29, 0x23, 0x25, 0x5F, 0x5D, 0x5E, 0xC0, 0xC6
VEC_TIMER0, VEC_USART_RX = 0x20, 0x24
C, Z, N = 0, 1, 2


def load_hex(path: str) -> dict[int, int]:
    prog = {}
    for line in open(path):
        n, addr, kind = int(line[1:3], 16), int(line[3:7], 16), int(line[7:9], 16)
        if kind == 0:
            data = bytes.fromhex(line[9:9 + 2 * n])
            for i in range(0, n, 2):
                prog[(addr + i) // 2] = data[i] | data[i + 1] << 8
    return prog


class Cpu:
    def __init__(self, prog: dict[int, int], inputs: int):
        self.prog, self.d = prog, bytearray(0x900)
        self.pc, self.irq_on, self.irqs, self.tx = 0, False, [], []
        self.d[UCSR0A] = 1 << 5             # transmitter always ready
        self.set_inputs(inputs)

    def set_inputs(self, active: int) -> None:
        """Bit n = DI(n+1) energised: the optocoupler pulls the pin low."""
        low = ~active & 0xFF
        self.d[PIND], self.d[PINB] = (low << 2) & 0xFC | 3, low >> 6

    # -- helpers
    def flags(self, **kw) -> None:
        for name, v in kw.items():
            b = 1 << {"c": C, "z": Z, "n": N}[name]
            self.d[SREG] = self.d[SREG] & ~b | (b if v else 0)

    def push(self, v: int) -> None:
        sp = self.d[SPL] | self.d[SPH] << 8
        self.d[sp] = v & 0xFF
        self.d[SPL], self.d[SPH] = (sp - 1) & 0xFF, (sp - 1) >> 8

    def pop(self) -> int:
        sp = (self.d[SPL] | self.d[SPH] << 8) + 1
        self.d[SPL], self.d[SPH] = sp & 0xFF, sp >> 8
        return self.d[sp]

    def call(self, addr: int) -> None:
        self.push(self.pc & 0xFF)
        self.push(self.pc >> 8)
        self.pc = addr

    def ret(self) -> None:
        hi = self.pop()
        self.pc = hi << 8 | self.pop()

    def store(self, addr: int, v: int) -> None:
        if addr == UDR0:
            self.tx.append(v)
        else:
            self.d[addr] = v

    def skip(self) -> None:
        self.pc += 2 if self.prog[self.pc] & 0xFC0F == 0x9000 else 1     # lds/sts take two words

    def result(self, reg: int, v: int, **kw) -> None:
        self.d[reg] = v & 0xFF
        self.flags(z=v & 0xFF == 0, n=v >> 7 & 1, **kw)

    def compare(self, a: int, b: int) -> int:
        r = (a - b) & 0xFF
        self.flags(c=b > a, z=r == 0, n=r >> 7)
        return r

    # -- one instruction
    def step(self) -> None:
        if self.irq_on and self.irqs:
            self.irq_on = False
            self.call(self.irqs.pop(0))
        d, op = self.d, self.prog[self.pc]
        self.pc += 1
        rd, rr = op >> 4 & 31, op & 15 | op >> 5 & 16
        rh, k = 16 + (op >> 4 & 15), op & 15 | op >> 4 & 0xF0
        rel12 = (op & 0xFFF) - (0x1000 if op & 0x800 else 0)
        top, mid, low = op >> 12, op & 0xFC00, op & 0xFE0F
        if op == 0x9478:                                    # sei
            self.irq_on = True
        elif op in (0x9508, 0x9518):                        # ret, reti
            self.ret()
            self.irq_on |= op == 0x9518
        elif top == 0xC:                                    # rjmp
            self.pc += rel12
        elif top == 0xD:                                    # rcall
            self.call(self.pc + rel12)
        elif top == 0xE:                                    # ldi
            d[rh] = k
        elif top == 0x3:                                    # cpi
            self.compare(d[rh], k)
        elif top == 0x5:                                    # subi
            d[rh] = self.compare(d[rh], k)
        elif top == 0x6:                                    # ori
            self.result(rh, d[rh] | k)
        elif top == 0x7:                                    # andi
            self.result(rh, d[rh] & k)
        elif mid in (0x0C00, 0x1C00):                       # add, adc
            s = d[rd] + d[rr] + (d[SREG] & 1 if mid == 0x1C00 else 0)
            self.result(rd, s, c=s > 255)
        elif mid == 0x1400:                                 # cp
            self.compare(d[rd], d[rr])
        elif mid == 0x2000:                                 # and, tst
            self.result(rd, d[rd] & d[rr])
        elif mid == 0x2400:                                 # eor, clr
            self.result(rd, d[rd] ^ d[rr])
        elif mid == 0x2800:                                 # or
            self.result(rd, d[rd] | d[rr])
        elif mid == 0x2C00:                                 # mov
            d[rd] = d[rr]
        elif top == 0xB:                                    # in, out
            io = 0x20 + (op & 15 | op >> 5 & 0x30)
            if op & 0x800:
                self.store(io, d[rd])
            else:
                d[rd] = d[io]
        elif low in (0x9000, 0x9200):                       # lds, sts
            addr = self.prog[self.pc]
            self.pc += 1
            if low == 0x9000:
                d[rd] = d[addr]
            else:
                self.store(addr, d[rd])
        elif low in (0x900C, 0x900D, 0x920C):               # ld X, ld X+, st X
            x = d[26] | d[27] << 8
            if low == 0x920C:
                self.store(x, d[rd])
            else:
                d[rd] = d[x]
            if low == 0x900D:
                d[26], d[27] = (x + 1) & 0xFF, (x + 1) >> 8
        elif low == 0x920F:                                 # push
            self.push(d[rd])
        elif low == 0x900F:                                 # pop
            d[rd] = self.pop()
        elif low in (0x9403, 0x940A):                       # inc, dec
            self.result(rd, d[rd] + (1 if low == 0x9403 else 255) & 0xFF)
        elif low in (0x9406, 0x9407):                       # lsr, ror
            carry = d[SREG] & 1 if low == 0x9407 else 0
            self.result(rd, d[rd] >> 1 | carry << 7, c=d[rd] & 1)
        elif top == 0x9 and op & 0x0C00 == 0x0800:          # cbi, sbic, sbi, sbis
            io, bit, kind = 0x20 + (op >> 3 & 31), 1 << (op & 7), op >> 8 & 3
            if kind == 0:
                d[io] &= ~bit & 0xFF
            elif kind == 2:
                d[io] |= bit
            elif bool(d[io] & bit) == (kind == 3):
                self.skip()
        elif op & 0xFC08 == 0xFC00:                         # sbrc, sbrs
            if bool(d[rd] >> (op & 7) & 1) == bool(op & 0x200):
                self.skip()
        elif op & 0xF800 == 0xF000:                         # brbs, brbc
            off = (op >> 3 & 127) - (128 if op & 0x200 else 0)
            if bool(d[SREG] >> (op & 7) & 1) != bool(op & 0x400):
                self.pc += off
        elif op:
            raise SystemExit(f"opcode {op:04x} at {self.pc - 1:04x} is not in the model")

    # -- the outside world
    def run_ms(self, n: int) -> None:
        for _ in range(n):
            self.irqs.append(VEC_TIMER0)
            for _ in range(1500):
                self.step()

    def ask(self, start: int, qty: int, fc: int = 2, unit: int = 1, spoil: int = 0) -> bytes:
        frame = with_crc(unit, fc, start >> 8, start & 255, qty >> 8, qty & 255)
        self.tx = []
        for byte in frame[:-1] + bytes([frame[-1] ^ spoil]):
            self.d[UDR0] = byte
            self.irqs.append(VEC_USART_RX)
            for _ in range(300):
                self.step()
        self.run_ms(8)
        return bytes(self.tx)


def with_crc(*body: int) -> bytes:
    crc = 0xFFFF
    for byte in body:
        crc ^= byte
        for _ in range(8):
            crc = crc >> 1 ^ (0xA001 if crc & 1 else 0)
    return bytes(body) + bytes([crc & 0xFF, crc >> 8])


def main() -> int:
    prog, fails = load_hex(sys.argv[1]), []

    def check(name: str, got: bytes, *want: int) -> None:
        expected = with_crc(*want) if want else b""
        if got != expected:
            fails.append(f"{name}: got {got.hex() or 'silence'}, want {expected.hex() or 'silence'}")

    for active in [1 << n for n in range(8)] + [0x00, 0xFF]:
        cpu = Cpu(prog, active)
        cpu.run_ms(30)
        check(f"inputs {active:08b}", cpu.ask(0, 8), 1, 2, 1, active)
        if bool(cpu.d[PORTB] & 0x20) != bool(active):
            fails.append(f"inputs {active:08b}: ACT LED is wrong")
    cpu = Cpu(prog, 0b01101010)
    cpu.run_ms(30)
    check("DI3..DI5", cpu.ask(2, 3), 1, 2, 1, 0b010)
    check("function 3", cpu.ask(0, 1, fc=3), 1, 0x83, 1)
    check("address 8", cpu.ask(8, 1), 1, 0x82, 2)
    check("address 7, two inputs", cpu.ask(7, 2), 1, 0x82, 2)
    check("address 255, two inputs", cpu.ask(255, 2), 1, 0x82, 2)
    check("quantity 0", cpu.ask(0, 0), 1, 0x82, 3)
    check("quantity 9", cpu.ask(0, 9), 1, 0x82, 3)
    check("wrong CRC", cpu.ask(0, 8, spoil=1))
    check("other unit", cpu.ask(0, 8, unit=2))
    cpu.set_inputs(0)
    cpu.run_ms(5)
    check("5 ms after release: debounced", cpu.ask(0, 8), 1, 2, 1, 0b01101010)
    cpu.run_ms(30)
    check("released", cpu.ask(0, 8), 1, 2, 1, 0)
    for f in fails:
        print("FAIL", f)
    print(f"di_modbus: {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
