# Optional MP/M II resident processes. GENSYS does not load these by default.
TNYLPO ?= tnylpo
ISIS ?= isis
PLM80 = :F1:plm80
ifdef PLM80DIR
export ISIS_F4 := $(PLM80DIR)
PLM80 = :F4:plm80
endif
PAIRS = mpmstat sched spool
BANKED = $(addprefix obj/,$(addsuffix .brs,$(PAIRS)))
MODULES = $(BANKED) $(addprefix obj/,$(addsuffix .rsp,$(PAIRS)))
# PL/M-80 uses fixed scratch names in the working directory.
.NOTPARALLEL:
.PHONY: all clean check
.DELETE_ON_ERROR:
all: obj/abort.rsp $(MODULES)

obj:
	mkdir -p obj

obj/abort.rsp: abort.asm Makefile ../../dev/rmac80.com ../../dev/link80.com | obj
	cp $< obj/
	cd obj && $(TNYLPO) -n ../../../dev/rmac80.com abort
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' obj/abort.prn
	cd obj && mkfifo link.in && { trap '$(RM) link.in' 0; $(TNYLPO) ../../../dev/link80.com 'abort[or]' <>link.in; }
	test -s $@

obj/genmod.com: genmod.asm Makefile ../../dev/mac80.com | obj
	cp $< obj/
	cd obj && $(TNYLPO) -n ../../../dev/mac80.com genmod
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' obj/genmod.prn
	cd obj && pcdev_hexcom genmod && mv genmod.com genmod.bin
	# Clear GENMOD's workspace, including gaps between HEX records.
	dd if=obj/genmod.bin of=$@ bs=32768 conv=sync 2>/dev/null

obj/brspbi.obj: brspbi.asm Makefile | obj
	cp $< obj/
	cd obj && $(ISIS) :F2:asm80 brspbi.asm
	grep -Eiq 'ASSEMBLY COMPLETE,[[:space:]]*NO ERROR' obj/brspbi.lst

obj/mpmstat.rsp: msrsp.plm
obj/mpmstat.brs: msbrs.plm mscmn.plm
obj/sched.rsp: scrsp.plm
obj/sched.brs: scbrs.plm
obj/spool.rsp: sprsp.plm
obj/spool.brs: spbrs.plm
$(BANKED): obj/brspbi.obj
$(BANKED): LIBS = ,brspbi.obj,:F3:plm80.lib

obj/%.lit: %.lit | obj
	cp $< $@

# Locate each image at 0000h and 0100h to generate its bitmap.
$(MODULES): SRC = $(basename $(firstword $(filter %.plm,$^)))
$(MODULES): obj/genmod.com Makefile $(addprefix obj/,$(wildcard *.lit))
	cp $(filter %.plm,$^) obj/
	cd obj && $(ISIS) $(PLM80) $(firstword $(filter %.plm,$^)) debug 'workfiles(:F0:,:F0:)'
	grep -Eiq '^[[:space:]]*0 PROGRAM ERROR' obj/$(SRC).lst
	cd obj && $(ISIS) :F3:link '$(SRC).obj$(LIBS)' to $(SRC).mod
	cd obj && set -e && for page in 00 01; do \
	    $(ISIS) :F3:locate $(SRC).mod to $(SRC).abs "code($${page}00h)" 'stacksize(0)'; \
	    $(ISIS) :F3:objhex $(SRC).abs to $(SRC).hex; \
	    mv $(SRC).hex $(SRC).$$page; \
	done
	cd obj && cat $(SRC).00 $(SRC).01 > $(SRC).hex
	cd obj && $(TNYLPO) -n genmod $(SRC).hex $(@F) > $(SRC).log
	grep -q 'MODULE CONSTRUCTED' obj/$(SRC).log
	! grep -q 'RELOC ERROR' obj/$(SRC).log

check: all
	shasum -a 256 -c rsp.sha

clean:
	$(RM) -r obj
