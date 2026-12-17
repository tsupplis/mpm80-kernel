TOOLS=hexcom.prl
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
	printf ':0000000000\r\n' >> hexcom.hex
	awk '/^:/ && !/^:00/ {print}' hexcom.hi >> hexcom.hex
	printf ':0000000000\r\n' >> hexcom.hex

hexcom.prl: hexcom.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ '$$1000' > hexcom.log
	grep -q 'MODULE CONSTRUCTED' hexcom.log
	! grep -q 'RELOC ERROR' hexcom.log
	test -s $@

check: all

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
