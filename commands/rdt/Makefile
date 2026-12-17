TOOLS=rdt.prl
TNYLPO=tnylpo
MAC=$(TNYLPO) -n ../../dev/mac80.com
HEXCOM=pcdev_hexcom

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

genhex.com: genhex.asm Makefile
	$(MAC) genhex
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' genhex.prn
	$(HEXCOM) genhex

relddt.com: ddt1asm.hex ddt2mon.hex genmod.com
	cat ddt1asm.hex ddt2mon.hex > relddt.hex
	printf ':0000000000\r\n' >> relddt.hex
	awk '/^:/ && !/^:00/ {print}' ddt1asm.hi ddt2mon.hi >> relddt.hex
	printf ':0000000000\r\n' >> relddt.hex
	$(TNYLPO) -n genmod relddt.hex $@ > relddt.log
	grep -q 'MODULE CONSTRUCTED' relddt.log
	! grep -q 'RELOC ERROR' relddt.log

# Overlay the loader while preserving the debugger length at 0101h.
rdt.hex: relddt.com ddt0mov.hex genhex.com
	$(RM) $@ relddt.hex
	$(TNYLPO) -n genhex relddt 100
	awk '/^:/ && !/^:00/ {print}' relddt.hex ddt0mov.lo > $@
	printf ':0000000000\r\n' >> $@
	$(RM) relddt.hex
	$(TNYLPO) -n genhex relddt 200
	awk '/^:/ && !/^:00/ {print}' relddt.hex ddt0mov.hi >> $@
	printf ':0000000000\r\n' >> $@

rdt.prl: rdt.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ '$$z1500' > rdt.log
	grep -q 'MODULE CONSTRUCTED' rdt.log
	! grep -q 'RELOC ERROR' rdt.log
	test -s $@

check: all
	@echo "49d19c19e3cd2752cc8205e4c3e54907833626b8f28f0892893d896a9c4c2b48  $(TOOLS)" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi relddt.com genhex.com
