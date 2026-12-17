TOOLS=ver80.prl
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
	printf ':0000000000\r\n' >> ver80.hex
	awk '/^:/ && !/^:00/ {print}' ver80.hi >> ver80.hex
	printf ':0000000000\r\n' >> ver80.hex

ver80.prl: ver80.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > ver80.log
	grep -q 'MODULE CONSTRUCTED' ver80.log
	! grep -q 'RELOC ERROR' ver80.log
	test -s $@

check: all
	@echo "61f1037a95c89be78b344ab8cbe8604872e2275a9043fe114224546b2a189812  $(TOOLS)" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
