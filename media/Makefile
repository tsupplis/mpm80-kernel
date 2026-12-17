SIZES = 320 720 1440
OS_IMGS = $(foreach s,$(SIZES),mpm80-$(s).img)
DEV_IMGS = $(foreach s,$(SIZES),mpm80-$(s)-dev.img)
SYSTEM = dir user console pip submit
OS_CMDS = $(SYSTEM) abort asm80 dskreset dump ed edix era eraq mpmstat printer prlcom rdt ren sched sdir set show spool stat stopsplr tod type ver80
DEV_CMDS = asm80 ed pip submit
OS_FILES = $(foreach c,$(OS_CMDS),../commands/$(c)/$(c).prl)
DEV_FILES = $(wildcard ../dev/*.com ../dev/*.rel) $(foreach c,$(DEV_CMDS),../commands/$(c)/$(c).prl)
MEDIA_SRC = Makefile diskdefs ../tools/pack_media.py ../tools/pack_floppy_320.py ../tools/pack_floppy_order.py ../kernel/boot.bin ../kernel/loader.bin
MKMEDIA = python3 -B ../tools/pack_media.py --boot ../kernel/boot.bin --loader ../kernel/loader.bin


.PHONY: all clean
all: $(OS_IMGS) $(DEV_IMGS)

$(OS_IMGS): mpm80-%.img: ../kernel/mpm.sys $(OS_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size $* --system ../kernel/mpm.sys --sys-attr $(addsuffix .prl,$(SYSTEM)) -- $@ $(OS_FILES)

$(DEV_IMGS): mpm80-%-dev.img: $(DEV_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size $* $@ $(DEV_FILES)

.PHONY: dual
dual: mpm80-dual.img mpm80-320-dev.img mpmdual.cfg

mpm80-dual.img: ../kernel/dual.sys $(OS_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size 320 --system $< --sys-attr $(addsuffix .prl,$(SYSTEM)) -- $@ $(OS_FILES)

mpmdual.cfg: mpm80.cfg Makefile
	sed 's/size=128K/size=256K/' $< > $@
	grep -q 'size=256K' $@

clean:
	$(RM) mpm80-dual.img mpmdual.cfg
	$(RM) $(OS_IMGS) $(DEV_IMGS)
