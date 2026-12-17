SIZES = 320 720 1440
OS_IMGS = $(foreach s,$(SIZES),mpm80-$(s).img)
DEV_IMGS = $(foreach s,$(SIZES),mpm80-$(s)-dev.img)
SYSTEM = dir user console pip submit help80 ver80 ed edix
OS_CMDS = $(SYSTEM) abort asm80 cls dform dskreset dump era eraq hdmaint hexcom more mpmstat printer prlcom rdt ren sched sdir set show spool stat stopsplr tod type
DEV_CMDS = asm80 ed hexcom pip submit
OS_FILES = $(foreach c,$(OS_CMDS),../commands/$(c)/$(c).prl)
DEV_FILES = $(wildcard ../dev/*.com ../dev/*.rel) ../dev/bcload $(foreach c,$(DEV_CMDS),../commands/$(c)/$(c).prl)
MEDIA_SRC = Makefile diskdefs ../tools/pack_media.py ../tools/pack_floppy_320.py ../tools/pack_floppy_order.py ../commands/dform/bootsect.bin ../commands/dform/loader.bin
MKMEDIA = python3 -B ../tools/pack_media.py --boot ../commands/dform/bootsect.bin --loader ../commands/dform/loader.bin


.PHONY: all clean
all: $(OS_IMGS) $(DEV_IMGS)

$(OS_IMGS): mpm80-%.img: ../kernel/mpm.sys $(OS_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size $* --system ../kernel/mpm.sys --sys-attr $(addsuffix .prl,$(SYSTEM)) -- $@ $(OS_FILES)

$(DEV_IMGS): mpm80-%-dev.img: $(DEV_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size $* $@ $(DEV_FILES)

clean:
	$(RM) mpm80-dual.img mpmdual.cfg
	$(RM) $(OS_IMGS) $(DEV_IMGS)
