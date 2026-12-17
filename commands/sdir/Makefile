TOOLS=sdir.prl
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
	$(ISIS) $(PLM80) $< debug 'workfiles(:F0:,:F0:)'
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

%.mod: x%.obj dm.obj sn.obj dse.obj dso.obj dsh.obj dp.obj da.obj dts.obj Makefile
	$(RM) $@
	$(ISIS) :F3:link 'dm.obj,sn.obj,dse.obj,dso.obj,dsh.obj,dp.obj,da.obj,dts.obj,x$*.obj,:F3:plm80.lib' to $@
	test -s $@

%.abs: %.mod Makefile
	$(RM) $@
	$(ISIS) :F3:locate $< to $@ 'code($*h)' 'stacksize(50)'
	test -s $@

%.hex: %.abs Makefile
	$(RM) $@
	$(ISIS) :F3:objhex $< to $@
	test -s $@

sdir.hex: 0100.hex 0200.hex
	cat $^ > $@

sdir.prl: sdir.hex genmod.com
	$(RM) $@
	$(TNYLPO) -n genmod $< $@ > sdir.log
	grep -q 'MODULE CONSTRUCTED' sdir.log
	! grep -q 'RELOC ERROR' sdir.log
	test -s $@

check: all
	@echo "ab6c24163379430afe59f6227e5d985412ec98c25211edc0cf71e096ac3e4533  $(TOOLS)" | shasum -a 256 -c -

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.hex genmod.com genmod.bin *.log *.obj *.abs *.mod *.lst x0200.asm
