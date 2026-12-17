TOOLS=asm80.prl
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

MODULES=as0com as1io as2scan as3sym as4sear as5oper as6main
asm80.hex: $(addsuffix .hex,$(MODULES))
	cat $^ > $@
	printf ':0000000000\r\n' >> $@
	awk '/^:/ && !/^:00/ {print}' $(addsuffix .hi,$(MODULES)) >> $@
	printf ':0000000000\r\n' >> $@

asm80.prl: asm80.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ '$$1000' > asm80.log
	grep -q 'MODULE CONSTRUCTED' asm80.log
	! grep -q 'RELOC ERROR' asm80.log
	test -s $@

check: all
	@echo "8d66b2ad5586e9e5c55f3a7380746e9094ac4fd6041446435fe739db574614d6  $(TOOLS)" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
