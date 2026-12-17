TOOLS=dform.prl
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
	printf ':0000000000\r\n' >> dform.hex
	awk '/^:/ && !/^:00/ {print}' dform.hi >> dform.hex
	printf ':0000000000\r\n' >> dform.hex

dform.prl: dform.hex genmod.com boot.dat
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > dform.log
	grep -q 'MODULE CONSTRUCTED' dform.log
	! grep -q 'RELOC ERROR' dform.log
	test -s $@

	# The last 4 KiB of the module is plain data, before the relocation bitmap.
	python3 -c 'from pathlib import Path; p=Path("$@"); data=bytearray(p.read_bytes()); \
	    end=256+int.from_bytes(data[1:3],"little"); track=Path("boot.dat").read_bytes(); \
	    assert len(track)==4096 and data[end-4096:end]==bytes(4096); \
	    data[end-4096:end]=track; p.write_bytes(data)'

check: all
	@echo "cce7e9cc88decfbb6765c6320596dafb133e6d88407f0faf58afa67306834d33  $(TOOLS)" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.lo *.hi
