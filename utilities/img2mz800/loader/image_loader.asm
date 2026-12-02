; MZ-800 16-colour image loader.
;
; Booted from tape by the MZ-800 IPL. Prints a ready message, then reads the
; NEXT file on the tape (a 32000-byte image: planes I-IV of 8000 bytes, see
; mz800img/imagefile.py) into RAM, switches to 320x200 16 colours and copies
; each plane to VRAM. Pressing N then reads the next image from the tape.
;
; Assemble:  sjasmplus --nologo loader/image_loader.asm   (writes build/image_loader.mzf)
;
; Hardware references (mz800emu, github.com/michalhucik/mz800emu):
;   GDG registers DMD/PAL/border   src/emulator/mzarch/mz800/gdg/mz800_gdg.c
;   WF register, VRAM at 8000h     src/emulator/mzarch/mz800/gdg/mz800_vramctrl.c
;   IN E0h/E1h, OUT E2h/E3h        src/emulator/mzarch/mz800/memory/mz800_memory.c
;   Monitor RDINF/RDDATA, 10F0h    ROM 0027h/002Ah, mz800/cmt/mz800_cmthack.c
;   MZF header                     src/libs/mzf/mzf.h
;   8255 at D0h-D3h, key matrix    src/emulator/mzarch/mz800/mz800_iorq.c,
;                                  src/emulator/hw-generic/pio8255/pio8255.c
;
; Error signal: border turns red (tape error) or yellow (file is not 32000
; bytes) and the loader stops.

; ---------------------------------------------------------------- memory map
LOADER_ADDRESS      EQU 2000h       ; above 1000h-1FFFh, which IN E0h covers with CG-ROM
BUFFER              EQU 2100h       ; must match IMAGE_LOAD_ADDRESS in mz800img/imagefile.py
PLANE_SIZE          EQU 8000        ; 40 bytes x 200 lines
PLANE_COUNT         EQU 4
IMAGE_SIZE          EQU PLANE_SIZE * PLANE_COUNT
VRAM                EQU 8000h       ; 8000h-9FFFh while mapped, 320-wide modes
VRAM_END            EQU 0A000h
PLANE_IV_SOURCE     EQU BUFFER + 3 * PLANE_SIZE
PLANE_IV_RELOCATED  EQU VRAM_END    ; A000h stays RAM with VRAM mapped
STACK_SIZE          EQU 32

; ------------------------------------------------------------ monitor ROM
; MZ-700 monitor (1Z-013B). Its tape routines reach the 8255 at E000h-E002h,
; which only exists in MZ-700 mode, so the loader selects that mode first.
MONITOR_LETNL       EQU 0006h       ; move the cursor to a new line
MONITOR_PRNT        EQU 0012h       ; print the character in A
CLEAR_SCREEN_CODE   EQU 16h         ; PRNT control code; the IPL clears with it (ROM E878h)
MONITOR_MSG         EQU 0015h       ; print the string at DE, ended by MESSAGE_TERMINATOR
MESSAGE_TERMINATOR  EQU 0Dh
MONITOR_RDINF       EQU 0027h       ; read next header to 10F0h; CY=1 on error
MONITOR_RDDATA      EQU 002Ah       ; read (HEADER_SIZE_FIELD) bytes to (HEADER_LOAD_FIELD)
HEADER_SIZE_FIELD   EQU 1102h
HEADER_LOAD_FIELD   EQU 1104h

; ------------------------------------------------------------ memory mapping
PORT_MAP_VRAM       EQU 0E0h        ; IN: CG-ROM at 1000h, VRAM at 8000h
PORT_UNMAP_VRAM     EQU 0E1h        ; IN: RAM at 1000h and 8000h
PORT_MAP_ROM_LOW    EQU 0E2h        ; OUT: monitor ROM at 0000h
PORT_MAP_ROM_HIGH   EQU 0E3h        ; OUT: ROM at E000h

; ------------------------------------------------------------ GDG
PORT_WF             EQU 0CCh        ; write format: mode bits 7-5, planes IV..I bits 3-0
WF_SINGLE           EQU 00h
WF_PLANE_I          EQU 01h
WF_PLANE_II         EQU 02h
WF_PLANE_III        EQU 04h
WF_PLANE_IV         EQU 08h
WF_ALL_PLANES       EQU WF_PLANE_I | WF_PLANE_II | WF_PLANE_III | WF_PLANE_IV
PORT_DMD            EQU 0CEh
DMD_320X200_16      EQU 02h         ; MZ-800 mode, 320 wide, HICOLOR
DMD_MZ700           EQU 08h         ; MZ-700 text mode, 8255 at E000h
PORT_BORDER         EQU 06CFh       ; 16-bit: OUT (C),A with BC = this
PORT_PALETTE        EQU 0F0h
PAL_SELECT_GROUP    EQU 40h         ; bit 6 set: bits 1-0 = active palette group
PAL_GROUP           EQU 0
PAL_SLOT_SHIFT      EQU 4           ; bit 6 clear: bits 5-4 slot, bits 3-0 IGRB colour
PAL_SLOT_COUNT      EQU 4
PAL_IDENTITY_STEP   EQU (1 << PAL_SLOT_SHIFT) | 1   ; slot n -> colour n

;---------------------------------------------------------------- keyboard
; In MZ-800 mode the 8255 is I/O-mapped. Port A bits 3-0 select a key column,
; port B returns that column's keys, active low. Bits 7-4 of port A stay high:
; bit 7 low would reset the cursor timer, bits 5-4 low would strobe the joysticks.
PORT_KEY_COLUMN     EQU 0D0h        ; 8255 port A
PORT_KEY_ROWS       EQU 0D1h        ; 8255 port B
KEY_COLUMN_IDLE     EQU 0F0h
KEY_N_COLUMN        EQU 3
KEY_N_BIT           EQU 2

COLOUR_BLACK        EQU 0
COLOUR_RED          EQU 2
COLOUR_YELLOW       EQU 6

; ------------------------------------------------------------ MZF header
MZF_OBJECT_TYPE     EQU 01h
MZF_NAME_LENGTH     EQU 16
MZF_NAME_TERMINATOR EQU 0Dh
MZF_COMMENT_LENGTH  EQU 104

        OUTPUT  "build/image_loader.mzf"

        DB      MZF_OBJECT_TYPE
mzf_name:
        DB      "IMAGE LOADER"
        DS      MZF_NAME_LENGTH - ($ - mzf_name), MZF_NAME_TERMINATOR
        DB      MZF_NAME_TERMINATOR
        DW      loader_end - loader_start
        DW      LOADER_ADDRESS
        DW      LOADER_ADDRESS
        DS      MZF_COMMENT_LENGTH, 0

        ORG     LOADER_ADDRESS  ; fileorg-ok: header precedes code in the MZF, no padding wanted
loader_start:
        di
        ld      sp, stack_top
        out     (PORT_MAP_ROM_LOW), a
        out     (PORT_MAP_ROM_HIGH), a  ; in MZ-700 mode this also maps text VRAM at D000h
next_image:
        in      a, (PORT_UNMAP_VRAM)    ; the image buffer runs through 8000h-9FFFh
        ld      a, DMD_MZ700            ; the monitor's tape routines need the 8255 at E000h
        out     (PORT_DMD), a

        ld      a, CLEAR_SCREEN_CODE
        call    MONITOR_PRNT
        ld      de, ready_message
        call    MONITOR_MSG
        call    MONITOR_LETNL           ; park the cursor below the message

        call    MONITOR_RDINF
        jr      c, tape_error
        ld      hl, (HEADER_SIZE_FIELD)
        ld      de, IMAGE_SIZE
        or      a
        sbc     hl, de
        jr      nz, wrong_size
        ld      hl, BUFFER              ; ignore the file's own load address
        ld      (HEADER_LOAD_FIELD), hl
        call    MONITOR_RDDATA
        jr      c, tape_error
        di

        ; Plane IV's data straddles 8000h; move it clear of the VRAM window.
        ld      hl, PLANE_IV_SOURCE
        ld      de, PLANE_IV_RELOCATED
        ld      bc, PLANE_SIZE
        ldir

        ld      a, DMD_320X200_16
        out     (PORT_DMD), a
        ld      a, COLOUR_BLACK
        call    set_border
        call    set_identity_palette

        in      a, (PORT_MAP_VRAM)
        call    clear_screen

        ld      a, WF_SINGLE | WF_PLANE_I
        ld      hl, BUFFER
        call    copy_plane
        ld      a, WF_SINGLE | WF_PLANE_II
        call    copy_plane              ; HL continues from the previous plane
        ld      a, WF_SINGLE | WF_PLANE_III
        call    copy_plane
        ld      a, WF_SINGLE | WF_PLANE_IV
        ld      hl, PLANE_IV_RELOCATED
        call    copy_plane

        call    wait_for_key_n
        jr      next_image

stop:
        jr      stop

tape_error:
        ld      a, COLOUR_RED
        jr      signal_error
wrong_size:
        ld      a, COLOUR_YELLOW
signal_error:
        di
        call    set_border
        jr      stop

; A = IGRB colour
set_border:
        ld      bc, PORT_BORDER
        out     (c), a
        ret

; Group PAL_GROUP's four slots map to themselves, so every pixel value is its colour code.
set_identity_palette:
        ld      a, PAL_SELECT_GROUP | PAL_GROUP
        out     (PORT_PALETTE), a
        ld      a, PAL_GROUP * PAL_SLOT_COUNT   ; slot 0 -> first colour of the group
        ld      b, PAL_SLOT_COUNT
.next_slot:
        out     (PORT_PALETTE), a
        add     a, PAL_IDENTITY_STEP
        djnz    .next_slot
        ret

; Writes zero to every visible byte of all four planes, without reading VRAM.
clear_screen:
        ld      a, WF_SINGLE | WF_ALL_PLANES
        out     (PORT_WF), a
        ld      hl, VRAM
        ld      bc, PLANE_SIZE
.next_byte:
        ld      (hl), 0
        inc     hl
        dec     bc
        ld      a, b
        or      c
        jr      nz, .next_byte
        ret

; Returns once N is held down. Needs MZ-800 mode, where the 8255 is I/O-mapped.
wait_for_key_n:
        ld      a, KEY_COLUMN_IDLE | KEY_N_COLUMN
        out     (PORT_KEY_COLUMN), a
.poll:
        in      a, (PORT_KEY_ROWS)
        bit     KEY_N_BIT, a
        jr      nz, .poll
        ret

; A = WF value selecting one plane, HL = source. Returns HL past the source.
copy_plane:
        out     (PORT_WF), a
        ld      de, VRAM
        ld      bc, PLANE_SIZE
        ldir
        ret

ready_message:
        DB      "READY - PLAY IMAGE TAPE", MESSAGE_TERMINATOR

        DS      STACK_SIZE, 0
stack_top:
loader_end:

        ASSERT  loader_end <= BUFFER
        ASSERT  PLANE_IV_RELOCATED + PLANE_SIZE <= 0E000h
