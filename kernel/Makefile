TNYLPO=tnylpo
MAC=$(TNYLPO) -n ../dev/mac80.com
HEXCOM=pcdev_hexcom
ASM86 ?= cpm86_asm86
H862BIN ?= pcdev_h862bin
GENCMD ?= cpm86_gencmd

.PHONY: all check clean
.DELETE_ON_ERROR:
all: mpm.sys boot.bin loader.bin

v20bios.hex xios.hex: map80.lib svc80.lib
pcvideo.h86: profile.lib
%.hex: %.asm Makefile ../dev/mac80.com
	$(RM) $@
	$(MAC) $*
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $*.prn

%.com: %.hex Makefile
	HEXCOM_NO_PAD=1 $(HEXCOM) $*

NATIVE = lineedit.h86 pcbank.h86 pcclock.h86 pcdisk.h86 pchdisk.h86 mpm80.h86 pcports.h86 pcvideo.h86
$(NATIVE): pcio.lib
mpm80.h86 pcbank.h86 pcclock.h86: map80.lib
mpm80.h86 pcclock.h86 pcdisk.h86 pcports.h86: svc80.lib
pcbank.h86 pcclock.h86: layout.lib
pcdisk.h86: pcdisks.lib
%.h86: %.a86 Makefile
	$(RM) $@
	$(ASM86) $*
	test -s $@

%.bin: %.h86
	$(H862BIN) $< $@

# One banked link places CSEG before the common data of both components.
# Keep RBDOS last, directly after the dispatch slots owned by CLBDOS.
MPM_OBJ = obj/mpm
MPM_INPUTS = $(addprefix $(MPM_OBJ)/,gensys.com bnkbdos.spr xdos.spr bnkxdos.spr tmp.spr)
XDOS = ver datapg cli queue rlsmx rlsdev tick clock memmgr flag th lst mpm attach xdos dsptch patch xdosif clbdos rbdos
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

# The short object name keeps LINK's command tail below 127 bytes.
$(MPM_OBJ)/rbdos.asm: resbdos1.asm conbdos.asm | $(MPM_OBJ)
	cat $^ > $@
$(MPM_OBJ)/bnkbdos.asm: bnkbdos1.asm bdos30.asm | $(MPM_OBJ)
	cat $^ > $@
$(MPM_OBJ)/%.asm: %.asm | $(MPM_OBJ)
	cp $< $@

$(MPM_OBJ)/map80.lib: map80.lib | $(MPM_OBJ)
	cp $< $@
$(MPM_OBJ)/tmpsub.rel $(MPM_OBJ)/bnkbdos.rel $(MPM_OBJ)/xdos.rel $(MPM_OBJ)/rbdos.rel: $(MPM_OBJ)/map80.lib
$(MPM_OBJ)/%.rel: $(MPM_OBJ)/%.asm Makefile
	cd $(MPM_OBJ) && $(TNYLPO) -n ../../../dev/rmac80.com $*
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $(MPM_OBJ)/$*.prn

$(MPM_OBJ)/xdos.spr: $(addprefix $(MPM_OBJ)/,$(addsuffix .rel,$(XDOS)))
# TMP gets the XDOS base page from SYSDAT and the banner offset from LINK.
$(MPM_OBJ)/veroff.lib: $(MPM_OBJ)/xdos.spr
	awk '{sub(/\r$$/,""); for(i=2;i<=NF;i+=2) if($$i=="VER") a=$$(i-1)} \
	    END {if(a !~ /^00[0-9A-F][0-9A-F]$$/) exit 1; \
	         printf "veroff equ 0%sh\r\n",substr(a,3)}' $(@D)/xdos.sym > $@
$(MPM_OBJ)/tmpsub.rel: $(MPM_OBJ)/veroff.lib
$(MPM_OBJ)/tmp.spr: $(MPM_OBJ)/tmpsub.rel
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

# Use full copies when linked storage leaves the PCBANK layout.
layout.lib: $(MPM_OBJ)/system.bin v20bios.com Makefile
	# C400h-relative offsets. Common storage starts at +1E00h. SYINIT
	# installs two jumps just below the aligned RESBDOS header at +2800h.
	awk '{sub(/\r$$/,""); for(i=2;i<=NF;i+=2) sym[$$i]=$$(i-1)} \
	    END {n=split("SYSDAT TOD STKTBL MXPROC ENDP XBDOS",s," "); \
	         for(i=1;i<=n;i++) {a=sym[s[i]]; \
	           if(a !~ /^[0-9A-F][0-9A-F][0-9A-F][0-9A-F]$$/ || "x"a<"x1E00" || "x"a>"x27F9") exit 1} \
	         if(sym["RESVEC"]!="27FA" || sym["RESBAS"]!="2800" || sym["RESREM"]!="2809") exit 1; \
	         fast=(sym["SYSDAT"]=="1E97" && sym["CLITXT"]=="2393" && sym["CLIEND"]=="245D" && \
	               sym["STKTBL"]=="24F3" && sym["IDLEPD"]=="2547" && sym["ATTCHP"]=="25A7" && \
	               sym["INDISP"]=="26BB" && sym["MXPROC"]=="2708" && sym["ENDP"]=="27D5" && \
	               sym["XBDOS"]=="27E6" && sym["DPH"]=="F891" && sym["HDALV"]=="FB7F" && \
	               sym["DISKCQCB"]=="0134" && sym["JMPTOBRK"]=="01AE" && sym["COMMONFCB"]=="047F" && \
	               sym["COMMONDMA"]=="04A3" && sym["HOLDDMA"]=="04E8" && sym["COLUMN"]=="057F"); \
	         printf "fastcopy equ %d\r\ntodoff equ 0%sh\r\n",fast,sym["TOD"]}' $(MPM_OBJ)/rbdos.sym $(MPM_OBJ)/xdos.sym v20bios.sym > $@

# XIOS occupies one absolute page. Reserve 20 bytes for its flag-set stack.
$(MPM_OBJ)/bnkxios.spr: xios.com Makefile | $(MPM_OBJ)
	test $$(wc -c < $<) -gt 92 && test $$(wc -c < $<) -le 236
	printf '\000\000\001' | dd bs=256 conv=sync 2>/dev/null > $@
	dd if=$< bs=256 conv=sync 2>/dev/null >> $@
	dd if=/dev/zero bs=128 count=1 2>/dev/null >> $@

# GENSYS reads the resident processes and their banked portions by name.
RSP_FILES = $(addprefix rsp/obj/,abort.rsp mpmstat.rsp mpmstat.brs sched.rsp sched.brs)
.PHONY: rsp
rsp:
	$(MAKE) -C rsp $(patsubst rsp/%,%,$(RSP_FILES))
$(RSP_FILES): | rsp
	test -s $@

# Two TMPs, two application banks and common memory starting at E200h.
COMMON_PAGE := $(shell awk '{sub(/\r$$/,"")} $$1=="dualbas" && $$3 ~ /^0[0-9a-fA-F][0-9a-fA-F]00h$$/ {print substr($$3,2,2)}' map80.lib)
SEGMENTS = y 2 $(COMMON_PAGE) n y y y y '' '00,$(COMMON_PAGE),00,01' '00,$(COMMON_PAGE),00,02' y
$(MPM_OBJ)/mpm.sys: $(RSP_FILES) $(MPM_INPUTS) $(MPM_OBJ)/bnkxios.spr map80.lib Makefile
	test -n "$(COMMON_PAGE)"
	$(RM) $@ $(@D)/system.dat
	cp $(RSP_FILES) $(@D)/
	cd $(@D) && printf '%s\n' f7 2 1 6 y n '#18' a a '#8' '#16' '#8' '#16' $(SEGMENTS) | \
	    perl -e 'alarm 15; exec @ARGV' $(TNYLPO) -b -n gensys > gensys.log
	grep -q 'GENSYS DONE' $(@D)/gensys.log
	test -s $@

# Validate the selected SYSDAT layout before reversing the 128-byte records.
# The payload spans the first system page up to the CBIOS at F800h.
$(MPM_OBJ)/system.bin: $(MPM_OBJ)/mpm.sys Makefile
	perl -0777 -ne 'my @s = unpack("C*", $$_); \
	    my $$size = (0xf8 - $$s[16])*256; \
	    die "GENSYS layout incompatible with mpm80.a86\n" unless \
	      length($$_) >= 256 && length($$_) <= $$size && length($$_) == 128 * unpack("x120v", $$_) && \
	      "@s[0,1,3,4,5,7,8,11,12,13,14,16,20,21,22,23]" eq "247 2 255 255 0 245 236 196 242 245 161 132 0 226 0 1" && \
	      "@s[15,24,25,26,27,122,124,125,248,249,254,255]" eq "3 0 226 0 2 18 226 3 2 136 0 242" && \
	      "@s[80,81,82,83,243]" eq "0 247 192 246 246"; \
	    my $$data = substr($$_,0,256,""); \
	    my $$img = ("\0" x ($$size - 256 - length($$_))) . join("",reverse unpack("(a128)*", $$_)) . $$data; \
	    die "Invalid XIOS or XDOS vector\n" unless substr($$img,($$s[13]-0xf8)*256,3) eq pack("C3",0xc3,0x4b,$$s[13]) && \
	      substr($$img,($$s[11]-0xf8)*256,1) eq "\xc3"; print $$img' $< > $@
	test $$(wc -c < $@) -eq 29696

mpm80k.h86: $(NATIVE) ../tools/build_kernel_hex.py
	python3 ../tools/build_kernel_hex.py $(filter %.h86,$^) > $@

# Append the MP/M image at native offset 3B00h.
mpm.sys: mpm80k.h86 v20bios.com $(MPM_OBJ)/system.bin Makefile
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
	test $$(wc -c < $@) -eq 44928

check: all
	# Both 512-byte hard disk allocation vectors must fit in the bank.
	awk '{sub(/\r$$/,""); for(i=2;i<=NF;i++) if($$i=="HDALV") a=$$(i-1)} \
	    END {if(a=="" || a>"FC00") exit 1}' v20bios.sym

clean:
	$(RM) -r $(MPM_OBJ) obj/dual
	$(RM) layout.lib dual.sys dual.cmd
	$(RM) mpm.sys mpm80k.cmd v20bios.com xios.com *.bin *.hex *.h86 *.prn *.sym *.lst *.ref
