TOOLS=hdmaint.prl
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

ISIS ?= isis
PLM80 = :F1:plm80
ifdef PLM80DIR
export ISIS_F4 := $(PLM80DIR)
PLM80 = :F4:plm80
endif

%.obj: %.plm Makefile
	$(RM) $@
	$(ISIS) $(PLM80) $< optimize debug 'workfiles(:F0:,:F0:)'
	test -s $@
	grep -Eiq 'PL/M-?80.*V3\.1' $*.lst
	grep -Eiq '^[[:space:]]*0 PROGRAM ERROR' $*.lst

%.obj: %.asm Makefile
	$(RM) $@
	$(ISIS) :F2:asm80 $<
	test -s $@
	grep -Eiq 'ASSEMBLY COMPLETE,[[:space:]]*(0|NO) ERROR' $*.lst

# Shift the CLI bindings by one page for the second relocation pass.
x0200.asm: x0100.asm Makefile
	perl -pe 's/^offset\tequ\t0000h/offset\tequ\t0100h/' $< > $@
	! cmp -s $< $@

STAGES=mbr.bin bootsect.bin loader.bin
MODULES=hdmain.obj hdcon.obj part.obj volume.obj hdio.obj hdboot.obj

%.h86: %.a86 Makefile
	cpm86_asm86 $*
	test -s $@

%.bin: %.h86 bootchk.py
	python3 bootchk.py normalize $< $*.f86
	pcdev_h862bin $*.f86 $@

hdboot.asm: $(STAGES) bootchk.py
	python3 bootchk.py pack $@ $(STAGES)

%.mod: x%.obj $(MODULES) Makefile
	$(RM) $@
	$(ISIS) :F3:link 'hdmain.obj,hdcon.obj,part.obj,volume.obj,hdio.obj,hdboot.obj,x$*.obj,:F3:plm80.lib' to $@
	test -s $@

%.abs: %.mod Makefile
	$(RM) $@
	$(ISIS) :F3:locate $< to $@ 'code($*h)' 'stacksize(512)'
	test -s $@

%.hex: %.abs Makefile
	$(RM) $@
	$(ISIS) :F3:objhex $< to $@
	test -s $@

hdmaint.hex: 0100.hex 0200.hex
	cat $^ > $@

hdmaint.prl: hdmaint.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > hdmaint.log
	grep -q 'MODULE CONSTRUCTED' hdmaint.log
	! grep -q 'RELOC ERROR' hdmaint.log
	test -s $@

check: all $(STAGES)
	python3 bootchk.py check hdmaint.prl $(STAGES)

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.obj *.abs *.mod *.lst x0200.asm *.h86 *.f86 $(STAGES) hdboot.asm
