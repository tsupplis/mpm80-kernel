TOOLS=dform.prl
TNYLPO=tnylpo
MAC=$(TNYLPO) -n ../../dev/mac80.com
HEXCOM=pcdev_hexcom
ASM86 ?= cpm86_asm86
H862BIN ?= pcdev_h862bin

.PHONY: all check clean
.DELETE_ON_ERROR:
all: $(TOOLS)

genmod.com: genmod.asm Makefile
	$(MAC) genmod
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' genmod.prn
	$(HEXCOM) genmod
	mv genmod.com genmod.bin
	# Clear GENMOD's work area for gaps between Intel HEX records.
	dd if=genmod.bin of=$@ bs=32768 conv=sync 2>/dev/null

# Each MAC pass contributes one Intel HEX stream to GENMOD.
%.hex: %.asm Makefile
	$(RM) $@
	$(MAC) $*
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $*.prn
	mv $@ $*.lo
	$(MAC) $* '$$pzsz+r'
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $*.prn
	mv $@ $*.hi
	awk '/^:/ && !/^:00/ {print}' $*.lo > $@
	printf ':0000000000\r\n' >> dform.hex
	awk '/^:/ && !/^:00/ {print}' dform.hi >> dform.hex
	printf ':0000000000\r\n' >> dform.hex

dform.prl: dform.hex genmod.com boottrk.bin
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > dform.log
	grep -q 'MODULE CONSTRUCTED' dform.log
	! grep -q 'RELOC ERROR' dform.log
	test -s $@

	# The last 4 KiB of the module is plain data, before the relocation bitmap.
	python3 -c 'from pathlib import Path; p=Path("$@"); data=bytearray(p.read_bytes()); \
	    end=256+int.from_bytes(data[1:3],"little"); track=Path("boottrk.bin").read_bytes(); \
	    assert len(track)==4096 and data[end-4096:end]==bytes(4096); \
	    data[end-4096:end]=track; p.write_bytes(data)'

check: all

%.h86: %.a86 Makefile
	$(RM) $@
	$(ASM86) $*
	test -s $@

%.bin: %.h86
	$(H862BIN) $< $@

# DFORM adjusts the two geometry bytes at 510 and 511 for each format.
boottrk.bin: bootsect.bin loader.bin Makefile
	@test -s bootsect.bin && test "$$(wc -c < bootsect.bin)" -le 510
	@test -s loader.bin && test "$$(wc -c < loader.bin)" -le 1792
	python3 -c "import sys; sys.stdout.buffer.write(b'\xe5' * 4096)" > $@
	dd if=bootsect.bin of=$@ bs=1 conv=notrunc 2>/dev/null
	printf '\001' | dd of=$@ bs=1 seek=511 conv=notrunc 2>/dev/null
	dd if=loader.bin of=$@ bs=1 seek=2304 conv=notrunc 2>/dev/null

clean:
	$(RM) $(TOOLS) *.h86 *.lst bootsect.bin loader.bin boottrk.bin *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
