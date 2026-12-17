TNYLPO=tnylpo
MAC=$(TNYLPO) -n ../dev/mac80.com
HEXCOM=pcdev_hexcom
ASM86 ?= cpm86_asm86
H862BIN ?= pcdev_h862bin
GENCMD ?= cpm86_gencmd

.PHONY: all check clean
.DELETE_ON_ERROR:
all: mpm.sys boot.bin loader.bin

v20bios.hex xios.hex: map80.lib
xios.hex mpm80.h86 pcvideo.h86: profile.lib
%.hex: %.asm Makefile ../dev/mac80.com
	$(RM) $@
	$(MAC) $*
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $*.prn

%.com: %.hex Makefile
	HEXCOM_NO_PAD=1 $(HEXCOM) $*

mpm80.h86: map80.lib pcdisks.lib pcio.lib
pchdisk.h86 pcvideo.h86: pcio.lib
%.h86: %.a86 Makefile
	$(RM) $@
	$(ASM86) $*
	test -s $@

%.bin: %.h86
	$(H862BIN) $< $@

# Both profiles use the same DRI modules and resident CBIOS.
# Keep DRI's link order. All five SPR files and GENSYS are built locally.
MPM_OBJ = obj/mpm
MPM_INPUTS = $(addprefix $(MPM_OBJ)/,gensys.com resbdos.spr bnkbdos.spr xdos.spr bnkxdos.spr tmp.spr)
XDOS = ver datapg mpm rlsmx rlsdev cli tick clock attach xdos dsptch queue flag memmgr th lst patch clbdos xdosif
ISIS ?= isis
PLM80 = :F1:plm80
ifdef PLM80DIR
export ISIS_F4 := $(PLM80DIR)
PLM80 = :F4:plm80
endif

$(MPM_OBJ):
	mkdir -p $@

$(MPM_OBJ)/gensys.com: gensys.plm sysdat.lit ldrlwr.asm x0100.asm Makefile | $(MPM_OBJ)
	cp $(filter-out Makefile,$^) $(MPM_OBJ)/
	cd $(MPM_OBJ) && $(ISIS) $(PLM80) gensys.plm debug 'workfiles(:F0:,:F0:)'
	grep -Eiq '^[[:space:]]*0 PROGRAM ERROR' $(MPM_OBJ)/gensys.lst
	cd $(MPM_OBJ) && $(ISIS) :F2:asm80 ldrlwr.asm && $(ISIS) :F2:asm80 x0100.asm
	cd $(MPM_OBJ) && $(ISIS) :F3:link 'gensys.obj,ldrlwr.obj,x0100.obj,:F3:plm80.lib' to gensys.mod
	cd $(MPM_OBJ) && $(ISIS) :F3:locate gensys.mod to gensys.abs 'code(0100h)' 'stacksize(100)'
	cd $(MPM_OBJ) && $(ISIS) :F3:objhex gensys.abs to gensys.hex && $(HEXCOM) gensys

$(MPM_OBJ)/resbdos.asm: resbdos1.asm conbdos.asm | $(MPM_OBJ)
	cat $^ > $@
$(MPM_OBJ)/bnkbdos.asm: bnkbdos1.asm bdos30.asm | $(MPM_OBJ)
	cat $^ > $@
$(MPM_OBJ)/%.asm: %.asm | $(MPM_OBJ)
	cp $< $@

$(MPM_OBJ)/%.rel: $(MPM_OBJ)/%.asm Makefile
	cd $(MPM_OBJ) && $(TNYLPO) -n ../../../dev/rmac80.com $*
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $(MPM_OBJ)/$*.prn

$(MPM_OBJ)/xdos.spr: $(addprefix $(MPM_OBJ)/,$(addsuffix .rel,$(XDOS)))
$(MPM_OBJ)/tmp.spr: $(MPM_OBJ)/tmpsub.rel
$(MPM_OBJ)/resbdos.spr: $(MPM_OBJ)/resbdos.rel
$(MPM_OBJ)/bnkbdos.spr: $(MPM_OBJ)/bnkbdos.rel
$(MPM_OBJ)/bnkxdos.spr: $(MPM_OBJ)/bnkxdos.rel
# LINK treats readable stdin (including EOF) as a user abort.
empty :=
space := $(empty) $(empty)
comma := ,
$(filter %.spr,$(MPM_INPUTS)): Makefile
	cd $(MPM_OBJ) && mkfifo $(@F).in && { trap '$(RM) $(@F).in' 0; \
	    $(TNYLPO) ../../../dev/link80.com '$(@F)=$(subst $(space),$(comma),$(basename $(notdir $(filter %.rel,$^))))[os]' <> $(@F).in; }
	test -s $@

# Assemble the optional banked system separately. The default profile and
# the published images never depend on the experimental outputs.
DUAL = obj/dual
$(DUAL):
	mkdir -p $@

# The partial copy ranges in mpm80.a86 depend on this XDOS/RESBDOS
# layout. Fall back to copying all common memory if either module changes.
COMMON_SHA = 2a7727ba674755471f6ed4370e9d7d510a6744afa64cba53888ad657ee74cc4d
$(DUAL)/profile.lib: $(MPM_OBJ)/xdos.spr $(MPM_OBJ)/resbdos.spr Makefile | $(DUAL)
	@fast=0; if cat $(filter %.spr,$^) | shasum -a 256 | grep -q '^$(COMMON_SHA) '; then \
	    fast=1; else echo "New common modules. Using full bank copies."; fi; \
	    printf 'dual equ 1\r\nfastcopy equ %s\r\n' "$$fast" > $@
	# LINK emits TOD relative to XDOS. Resolve it before MP/M publishes DATAPG.
	awk '{sub(/\r$$/,""); for(i=2;i<=NF;i+=2) if($$i=="TOD") a=$$(i-1)} \
	    END {if(a !~ /^[0-9A-F][0-9A-F][0-9A-F][0-9A-F]$$/ || a>"21FB") exit 1; \
	         printf "todoff equ 0%sh\r\n",a}' $(MPM_OBJ)/xdos.sym >> $@

# Give the dual kernel room below the video driver. Keep the single
# image and the shared driver sources at their original settings.
$(DUAL)/pcio.lib: pcio.lib Makefile | $(DUAL)
	sed 's/^vidorg[[:space:]].*/vidorg	equ	3000h/' $< > $@
	grep -q '^vidorg[[:space:]].*3000h' $@

$(DUAL)/%.lib: %.lib | $(DUAL)
	cp $< $@

$(DUAL)/xios.com: xios.asm $(DUAL)/map80.lib $(DUAL)/profile.lib ../dev/mac80.com
	cp xios.asm $(@D)/
	cd $(@D) && $(TNYLPO) -n ../../../dev/mac80.com xios
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $(@D)/xios.prn
	cd $(@D) && HEXCOM_NO_PAD=1 $(HEXCOM) xios
	# Reserve the last 20 bytes for the XDOS flag-set stack.
	test $$(wc -c < $@) -le 236

$(DUAL)/mpm80.h86: $(DUAL)/map80.lib $(DUAL)/pcdisks.lib
$(DUAL)/mpm80.h86 $(DUAL)/pcvideo.h86: $(DUAL)/%.h86: %.a86 $(DUAL)/pcio.lib $(DUAL)/profile.lib
	cp $< $(@D)/
	cd $(@D) && $(ASM86) $*
	test -s $@

# Both XIOS variants are one absolute page with an empty relocation bitmap.
$(DUAL)/bnkxios.spr: $(DUAL)/xios.com Makefile
$(MPM_OBJ)/resxios.spr: xios.com Makefile | $(MPM_OBJ)
$(MPM_OBJ)/resxios.spr $(DUAL)/bnkxios.spr:
	test $$(wc -c < $<) -gt 92 && test $$(wc -c < $<) -le 256
	printf '\000\000\001' | dd bs=256 conv=sync 2>/dev/null > $@
	dd if=$< bs=256 conv=sync 2>/dev/null >> $@
	dd if=/dev/zero bs=128 count=1 2>/dev/null >> $@

# GENSYS uses fixed filenames. Keep separate SYSTEM.DAT and logs.
$(MPM_OBJ)/mpm.sys: $(MPM_INPUTS) $(MPM_OBJ)/resxios.spr Makefile
$(MPM_OBJ)/mpm.sys: CONSOLES = 1
$(MPM_OBJ)/mpm.sys: SEGMENTS = n 1 n y '' '00,99,00' y
# Only the dual build loads these resident processes and banked portions.
DUAL_RSP = $(addprefix rsp/obj/,abort.rsp mpmstat.rsp mpmstat.brs sched.rsp sched.brs)
.PHONY: dual-rsp
dual-rsp:
	$(MAKE) -C rsp $(patsubst rsp/%,%,$(DUAL_RSP))
$(DUAL_RSP): | dual-rsp
	test -s $@
$(DUAL)/mpm.sys: $(DUAL_RSP) $(MPM_INPUTS) $(DUAL)/bnkxios.spr Makefile
$(DUAL)/mpm.sys: CONSOLES = 2
$(DUAL)/mpm.sys: SEGMENTS = y 2 c2 n y y y y '' '00,c2,00,01' '00,c2,00,02' y
$(MPM_OBJ)/mpm.sys $(DUAL)/mpm.sys:
	$(RM) $@ $(@D)/system.dat
	if test "$(@D)" = "$(DUAL)"; then cp $(MPM_INPUTS) $(DUAL_RSP) $(@D)/; fi
	cd $(@D) && printf '%s\n' f7 $(CONSOLES) 1 6 y n '#18' a a '#8' '#16' '#8' '#16' $(SEGMENTS) | \
	    perl -e 'alarm 15; exec @ARGV' $(TNYLPO) -b -n gensys > gensys.log
	grep -q 'GENSYS DONE' $(@D)/gensys.log
	test -s $@

# Validate the selected SYSDAT layout before reversing the 128-byte records.
# The payload spans the first system page up to the CBIOS at F800h.
$(MPM_OBJ)/system.bin: LAYOUT = 247 1 0 0 198 197 153 0 153 0 0
$(DUAL)/system.bin: LAYOUT = 247 2 255 0 198 194 130 0 194 0 1
$(MPM_OBJ)/system.bin $(DUAL)/system.bin: %/system.bin: %/mpm.sys Makefile
	perl -0777 -ne 'my @s = unpack("C*", $$_); \
	    my $$size = (0xf8 - $$s[16])*256; \
	    die "GENSYS layout incompatible with mpm80.a86\n" unless \
	      length($$_) >= 256 && length($$_) <= $$size && length($$_) == 128 * unpack("x120v", $$_) && \
	      "@s[0,1,4,5,11,13,16,20,21,22,23]" eq "$(LAYOUT)" && \
	      ($$s[1] == 1 || "@s[15,24,25,26,27,122,124,125,248,249,254,255]" eq "3 0 194 0 2 18 194 3 2 134 0 195"); \
	    my $$data = substr($$_,0,256,""); \
	    my $$img = ("\0" x ($$size - 256 - length($$_))) . join("",reverse unpack("(a128)*", $$_)) . $$data; \
	    die "Invalid XIOS or XDOS vector\n" unless substr($$img,($$s[13]-0xf8)*256,3) eq pack("C3",0xc3,0x4b,$$s[13]) && \
	      substr($$img,-0x3200,1) eq "\xc3"; print $$img' $< > $@
	test $$(wc -c < $@) -eq $(if $(filter $(DUAL),$(@D)),30208,24320)

dual.h86: $(DUAL)/mpm80.h86 $(DUAL)/pcvideo.h86 pchdisk.h86 ../tools/build_kernel_hex.py
mpm80k.h86: mpm80.h86 pcvideo.h86 pchdisk.h86 ../tools/build_kernel_hex.py
mpm80k.h86 dual.h86:
	python3 ../tools/build_kernel_hex.py $(filter %.h86,$^) > $@

# Append the selected MP/M image at native offset 3B00h.
mpm.sys: mpm80k.h86 v20bios.com $(MPM_OBJ)/system.bin Makefile
dual.sys: dual.h86 v20bios.com $(DUAL)/system.bin Makefile
mpm.sys dual.sys:
	$(GENCMD) $< 8080 'CODE[A51,M0000]'
	test $$(wc -c < $(basename $<).cmd) -le 15232
	test -s v20bios.com && test $$(wc -c < v20bios.com) -le 2048
	perl -0777 -e 'my ($$cmd,$$bios,$$os) = (scalar <>,scalar <>,scalar <>); \
	    die "Bad native CMD group\n" unless unpack("C",$$cmd)==1 && unpack("x3v",$$cmd)==0x51; \
	    substr($$cmd,128,2048) = pack("a2048",$$bios); \
	    $$cmd = pack("a15232",$$cmd) . $$os; \
	    my $$paras = (length($$cmd)-128)/16; \
	    substr($$cmd,1,2) = substr($$cmd,5,2) = pack("v",$$paras); \
	    print $$cmd' $(basename $<).cmd v20bios.com $(filter %/system.bin,$^) > $@
	test $$(wc -c < $@) -eq $(if $(filter dual.sys,$@),45440,39552)

check: all
	shasum -a 256 -c boot.sha
	# Both 512-byte hard disk allocation vectors must fit in the bank.
	awk '{sub(/\r$$/,""); for(i=2;i<=NF;i++) if($$i=="HDALV") a=$$(i-1)} \
	    END {if(a=="" || a>"FC00") exit 1}' v20bios.sym

clean:
	$(RM) -r $(MPM_OBJ) $(DUAL)
	$(RM) dual.sys dual.cmd
	$(RM) mpm.sys mpm80k.cmd v20bios.com xios.com *.bin *.hex *.h86 *.prn *.sym *.lst *.ref
