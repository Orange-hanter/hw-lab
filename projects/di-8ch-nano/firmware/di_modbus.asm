; =============================================================================
; DIY DI-8CH — ATmega328P Modbus RTU slave (FC 0x02 Read Discrete Inputs)
; Target : ATmega328P @ 16 MHz (Arduino Nano / Uno compatible)
; UART   : 9600 8N1 (USB-UART CH340 on Nano)
; Slave  : unit id = 1
; Inputs : PD2..PD7, PB0, PB1  (active LOW, internal pull-ups)
; Map    : discrete 0..7 = DI1..DI8  (1 = contact closed / pin LOW)
;
; Assemble : make          (requires avra)
; Flash    : make flash    (requires avrdude)
; =============================================================================

.nolist
.include "m328Pdef.inc"
.list

; ---- constants --------------------------------------------------------------
.equ F_CPU          = 16000000
.equ BAUD           = 9600
.equ UBRR_VAL       = (F_CPU / (16 * BAUD)) - 1   ; 103 @ 16 MHz

.equ SLAVE_ID       = 1
.equ FC_READ_DI     = 0x02
.equ EXC_ILLEGAL_FN = 0x01
.equ EXC_ILLEGAL_ADDR = 0x02
.equ EXC_ILLEGAL_VAL  = 0x03

; Modbus RTU character time @ 9600 ≈ 1.04 ms; use ~2 ms tick via Timer0
.equ T35_TICKS      = 4          ; ~8 ms idle = end-of-frame (safe > 3.5 char)

.equ RX_BUF_SIZE    = 64
.equ DEBOUNCE_MS    = 20

; ---- SRAM -------------------------------------------------------------------
.dseg
.org SRAM_START
rx_buf:         .byte RX_BUF_SIZE
rx_len:         .byte 1
rx_ready:       .byte 1          ; 1 = complete frame waiting
idle_ticks:     .byte 1
di_raw:         .byte 1          ; instant sample
di_stable:      .byte 1          ; debounced bitmap DI1=bit0 .. DI8=bit7
di_prev:        .byte 1
debounce_cnt:   .byte 1
ms_div:         .byte 1

; ---- code -------------------------------------------------------------------
.cseg
.org 0x0000
    rjmp    reset
.org OVF0addr
    rjmp    timer0_ovf
.org URXCaddr
    rjmp    usart_rx

; =============================================================================
reset:
    clr     r1                   ; keep r1 as zero register
    ldi     r16, high(RAMEND)
    out     SPH, r16
    ldi     r16, low(RAMEND)
    out     SPL, r16

    ; ---- DI pins: PD2..PD7, PB0, PB1 as input + pull-up ----
    ; PORTD: clear DDR bits 2..7, set PORT bits 2..7
    in      r16, DDRD
    andi    r16, 0b00000011      ; keep PD0/PD1 (UART) as-is for now
    out     DDRD, r16
    in      r16, PORTD
    ori     r16, 0b11111100
    out     PORTD, r16

    ; PORTB: PB0, PB1 input+pullup; PB5 (Arduino LED) output
    in      r16, DDRB
    andi    r16, 0b11111100
    ori     r16, (1 << DDB5)
    out     DDRB, r16
    in      r16, PORTB
    ori     r16, 0b00000011
    out     PORTB, r16

    ; ---- UART 9600 8N1 ----
    ldi     r16, low(UBRR_VAL)
    sts     UBRR0L, r16
    ldi     r16, high(UBRR_VAL)
    sts     UBRR0H, r16
    ldi     r16, (1 << RXEN0) | (1 << TXEN0) | (1 << RXCIE0)
    sts     UCSR0B, r16
    ldi     r16, (1 << UCSZ01) | (1 << UCSZ00)   ; 8N1
    sts     UCSR0C, r16

    ; PD0=RX input, PD1=TX output (after UART enable)
    sbi     DDRD, DDD1
    cbi     DDRD, DDD0

    ; ---- Timer0 overflow ~2 ms @ 16 MHz / 64 / 256 ----
    ; 16e6/64 = 250 kHz; overflow every 256 → 1.024 ms; we count pairs in ISR
    ldi     r16, (1 << CS01) | (1 << CS00)       ; clk/64
    out     TCCR0B, r16
    ldi     r16, (1 << TOIE0)
    sts     TIMSK0, r16

    ; ---- clear state ----
    clr     r16
    sts     rx_len, r16
    sts     rx_ready, r16
    sts     idle_ticks, r16
    sts     di_raw, r16
    sts     di_stable, r16
    sts     di_prev, r16
    sts     debounce_cnt, r16
    sts     ms_div, r16

    sei

; =============================================================================
main:
    rcall   sample_inputs
    rcall   debounce_step

    lds     r16, rx_ready
    tst     r16
    breq    main
    rcall   handle_modbus
    clr     r16
    sts     rx_ready, r16
    sts     rx_len, r16
    rjmp    main

; =============================================================================
; Sample 8 DI into di_raw (bit=1 means active / pin LOW)
; =============================================================================
sample_inputs:
    clr     r17                  ; result bitmap
    ; PD2 → bit0
    sbis    PIND, PIND2
    ori     r17, 0x01
    ; PD3 → bit1
    sbis    PIND, PIND3
    ori     r17, 0x02
    ; PD4 → bit2
    sbis    PIND, PIND4
    ori     r17, 0x04
    ; PD5 → bit3
    sbis    PIND, PIND5
    ori     r17, 0x08
    ; PD6 → bit4
    sbis    PIND, PIND6
    ori     r17, 0x10
    ; PD7 → bit5
    sbis    PIND, PIND7
    ori     r17, 0x20
    ; PB0 → bit6
    sbis    PINB, PINB0
    ori     r17, 0x40
    ; PB1 → bit7
    sbis    PINB, PINB1
    ori     r17, 0x80
    sts     di_raw, r17
    ret

; =============================================================================
; Simple debounce: require DEBOUNCE_MS stable samples (called ~every main loop;
; paced by ms_div from timer). When ms_div hits 0 we consume one 1 ms slot.
; =============================================================================
debounce_step:
    lds     r16, ms_div
    tst     r16
    breq    deb_done
    dec     r16
    sts     ms_div, r16
    tst     r16
    brne    deb_done             ; wait until divider drained for 1 ms edge

    ; reload divider for next ~1 ms (timer sets ms_div=1 each overflow pair)
    ; compare raw vs prev
    lds     r16, di_raw
    lds     r17, di_prev
    cp      r16, r17
    breq    deb_same
    sts     di_prev, r16
    ldi     r18, DEBOUNCE_MS
    sts     debounce_cnt, r18
    rjmp    deb_done
deb_same:
    lds     r18, debounce_cnt
    tst     r18
    breq    deb_commit
    dec     r18
    sts     debounce_cnt, r18
    rjmp    deb_done
deb_commit:
    sts     di_stable, r16
    ; LED on while any contact is closed
    tst     r16
    breq    led_off
    sbi     PORTB, PORTB5
    rjmp    deb_done
led_off:
    cbi     PORTB, PORTB5
deb_done:
    ret

; =============================================================================
; Modbus RTU request handler (expects frame in rx_buf[0..rx_len-1])
; Short conditional branches stay local; long paths use rjmp trampolines.
; =============================================================================
handle_modbus:
    lds     r16, rx_len
    cpi     r16, 8               ; min ADU for FC02 request = 8 bytes
    brsh    hm_len_ok
    ret
hm_len_ok:

    ; CRC check
    lds     r20, rx_len
    subi    r20, 2               ; data length excluding CRC
    ldi     XL, low(rx_buf)
    ldi     XH, high(rx_buf)
    rcall   crc16_buf            ; r24=CRC lo, r25=CRC hi
    lds     r16, rx_len
    dec     r16
    dec     r16
    ldi     XL, low(rx_buf)
    ldi     XH, high(rx_buf)
    add     XL, r16
    adc     XH, r1
    ld      r16, X+              ; CRC lo on wire
    ld      r17, X               ; CRC hi on wire
    cp      r16, r24
    brne    hm_drop
    cp      r17, r25
    brne    hm_drop

    lds     r16, rx_buf
    cpi     r16, SLAVE_ID
    brne    hm_drop

    lds     r16, rx_buf + 1
    cpi     r16, FC_READ_DI
    breq    hm_fc_ok
    rjmp    hm_exc_fn
hm_fc_ok:

    lds     r18, rx_buf + 2      ; start hi
    lds     r19, rx_buf + 3      ; start lo
    tst     r18
    breq    hm_start_ok
    rjmp    hm_exc_addr
hm_start_ok:

    lds     r20, rx_buf + 4      ; qty hi
    lds     r21, rx_buf + 5      ; qty lo
    tst     r20
    brne    hm_bad_qty
    tst     r21
    breq    hm_bad_qty
    cpi     r21, 9
    brsh    hm_bad_qty
    cpi     r19, 8               ; also keeps start + qty from wrapping past 255
    brlo    hm_first_ok
    rjmp    hm_exc_addr
hm_first_ok:
    mov     r16, r19
    add     r16, r21
    cpi     r16, 9
    brlo    hm_qty_ok
    rjmp    hm_exc_addr
hm_bad_qty:
    rjmp    hm_exc_val
hm_qty_ok:
    rjmp    hm_reply_ok

hm_drop:
    ret

hm_exc_fn:
    ldi     r21, EXC_ILLEGAL_FN
    rjmp    hm_exception
hm_exc_addr:
    ldi     r21, EXC_ILLEGAL_ADDR
    rjmp    hm_exception
hm_exc_val:
    ldi     r21, EXC_ILLEGAL_VAL
hm_exception:
    ldi     r16, SLAVE_ID
    sts     rx_buf, r16
    lds     r16, rx_buf + 1
    ori     r16, 0x80
    sts     rx_buf + 1, r16
    sts     rx_buf + 2, r21
    ldi     r20, 3
    ldi     XL, low(rx_buf)
    ldi     XH, high(rx_buf)
    rcall   crc16_buf
    sts     rx_buf + 3, r24
    sts     rx_buf + 4, r25
    ldi     r20, 5
    rcall   uart_tx_n
    ret

; ---- success path -----------------------------------------------------------
hm_reply_ok:
    ldi     r16, SLAVE_ID
    sts     rx_buf, r16
    ldi     r16, FC_READ_DI
    sts     rx_buf + 1, r16
    ldi     r16, 1
    sts     rx_buf + 2, r16

    lds     r22, di_stable
    clr     r23                  ; packed data byte
    clr     r17                  ; output bit index
pack_loop:
    tst     r21
    breq    pack_done
    mov     r16, r19
    add     r16, r17             ; absolute DI index
    mov     r0, r22
    mov     r18, r16
shift_bit:
    tst     r18
    breq    bit_ready
    lsr     r0
    dec     r18
    rjmp    shift_bit
bit_ready:
    sbrs    r0, 0
    rjmp    bit_clear
    ldi     r16, 1
    mov     r18, r17
shift_set:
    tst     r18
    breq    do_or
    lsl     r16
    dec     r18
    rjmp    shift_set
do_or:
    or      r23, r16
bit_clear:
    inc     r17
    dec     r21
    rjmp    pack_loop
pack_done:
    sts     rx_buf + 3, r23
    ldi     r20, 4
    ldi     XL, low(rx_buf)
    ldi     XH, high(rx_buf)
    rcall   crc16_buf
    sts     rx_buf + 4, r24
    sts     rx_buf + 5, r25
    ldi     r20, 6
    rcall   uart_tx_n
    ret

; =============================================================================
; uart_tx_n: send r20 bytes from rx_buf
; =============================================================================
uart_tx_n:
    ldi     XL, low(rx_buf)
    ldi     XH, high(rx_buf)
tx_loop:
    ld      r16, X+
tx_wait:
    lds     r17, UCSR0A
    sbrs    r17, UDRE0
    rjmp    tx_wait
    sts     UDR0, r16
    dec     r20
    brne    tx_loop
    ret

; =============================================================================
; crc16_buf: Modbus CRC-16 over r20 bytes at X
; out: r24 = CRC low, r25 = CRC high
; clobbers r16,r17,r18,r19,r0
; =============================================================================
crc16_buf:
    ldi     r24, 0xFF
    ldi     r25, 0xFF
crc_byte:
    ld      r16, X+
    eor     r24, r16
    ldi     r18, 8
crc_bit:
    mov     r19, r24
    andi    r19, 0x01
    lsr     r25
    ror     r24
    tst     r19
    breq    crc_nobits
    ldi     r17, 0xA0
    eor     r25, r17
    ldi     r17, 0x01
    eor     r24, r17
crc_nobits:
    dec     r18
    brne    crc_bit
    dec     r20
    brne    crc_byte
    ret

; =============================================================================
; ISR: USART RX — append byte, reset idle timer
; =============================================================================
usart_rx:
    push    r16
    push    r17
    push    XL
    push    XH
    in      r16, SREG
    push    r16

    lds     r16, UDR0
    lds     r17, rx_ready
    tst     r17
    brne    urx_drop             ; busy processing previous frame

    lds     r17, rx_len
    cpi     r17, RX_BUF_SIZE
    brsh    urx_drop
    ldi     XL, low(rx_buf)
    ldi     XH, high(rx_buf)
    add     XL, r17
    adc     XH, r1
    st      X, r16
    inc     r17
    sts     rx_len, r17
    clr     r16
    sts     idle_ticks, r16

urx_drop:
    pop     r16
    out     SREG, r16
    pop     XH
    pop     XL
    pop     r17
    pop     r16
    reti

; =============================================================================
; ISR: Timer0 OVF ~1.024 ms — RTU idle detect + 1 ms timebase
; =============================================================================
timer0_ovf:
    push    r16
    push    r17
    in      r16, SREG
    push    r16

    ; 1 ms flag for debounce
    ldi     r16, 1
    sts     ms_div, r16

    lds     r16, rx_len
    tst     r16
    breq    t0_done
    lds     r17, rx_ready
    tst     r17
    brne    t0_done

    lds     r17, idle_ticks
    inc     r17
    sts     idle_ticks, r17
    cpi     r17, T35_TICKS
    brlo    t0_done
    ; end of frame
    ldi     r17, 1
    sts     rx_ready, r17
    clr     r17
    sts     idle_ticks, r17

t0_done:
    pop     r16
    out     SREG, r16
    pop     r17
    pop     r16
    reti
