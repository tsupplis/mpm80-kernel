TOOLS=help80.prl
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
	printf ':0000000000\r\n' >> help80.hex
	awk '/^:/ && !/^:00/ {print}' help80.hi >> help80.hex
	printf ':0000000000\r\n' >> help80.hex

help80.prl: help80.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > help80.log
	grep -q 'MODULE CONSTRUCTED' help80.log
	! grep -q 'RELOC ERROR' help80.log
	test -s $@

check: all
	@echo "7ff59b0c84ccd6674df57ddf9e2bd4d00444efdc88776587e685b1ccf6a8fffa  $(TOOLS)" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
