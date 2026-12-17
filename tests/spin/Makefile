TOOLS=spin.prl delay.prl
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
	printf ':0000000000\r\n' >> $*.hex
	awk '/^:/ && !/^:00/ {print}' $*.hi >> $*.hex
	printf ':0000000000\r\n' >> $*.hex

$(TOOLS): %.prl: %.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > $*.log
	grep -q 'MODULE CONSTRUCTED' $*.log
	! grep -q 'RELOC ERROR' $*.log
	test -s $@

check: all
	@echo "22bd15c8461fd1bcc8758f22ef80baa004867861e3328b46f9692eb6660387b6  spin.prl" | shasum -a 256 -c -
	@echo "64ebb544edf2c8f4e7a679f6a95070e24e14315d56d926815d37e1ea325681e4  delay.prl" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
