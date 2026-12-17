SIZES = 320 720 1440
OS_IMGS = $(foreach s,$(SIZES),mpm80-$(s).img)
DEV_IMGS = $(foreach s,$(SIZES),mpm80-$(s)-dev.img)
SYSTEM = dir user console pip submit
OS_CMDS = $(SYSTEM) abort asm80 cls dskreset dump ed edix era eraq hexcom more mpmstat printer prlcom rdt ren sched sdir set show spool stat stopsplr tod type ver80
DEV_CMDS = asm80 ed hexcom pip submit
OS_FILES = $(foreach c,$(OS_CMDS),../commands/$(c)/$(c).prl)
DEV_FILES = $(patsubst ../dev/mac80.com,mac80.com,$(wildcard ../dev/*.com ../dev/*.rel)) ../dev/bcload $(foreach c,$(DEV_CMDS),../commands/$(c)/$(c).prl)
MEDIA_SRC = Makefile diskdefs ../tools/pack_media.py ../tools/pack_floppy_320.py ../tools/pack_floppy_order.py ../kernel/boot.bin ../kernel/loader.bin
MKMEDIA = python3 -B ../tools/pack_media.py --boot ../kernel/boot.bin --loader ../kernel/loader.bin


.PHONY: all clean
all: $(OS_IMGS) $(DEV_IMGS)

# MAC 2.0 calls the listing/symbol close routine at both 2C8Bh and
# 2CB6h. MP/M invalidates the FCB on close. Keep the final call, also
# reached on write errors. Only disk B uses this copy (COM origin 100h).
.DELETE_ON_ERROR:
mac80.com: ../dev/mac80.com Makefile
	@echo "0b2ba3001b6b5ce33fce0c1c3dd0e0ed86119a565128d501360b52dd838d19d2  $<" | shasum -a 256 -c -
	perl -0777 -pe 'substr($$_,0x2c8b-0x100,3) = "\0" x 3' $< > $@

$(OS_IMGS): mpm80-%.img: ../kernel/mpm.sys $(OS_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size $* --system ../kernel/mpm.sys --sys-attr $(addsuffix .prl,$(SYSTEM)) -- $@ $(OS_FILES)

$(DEV_IMGS): mpm80-%-dev.img: $(DEV_FILES) $(MEDIA_SRC)
	$(MKMEDIA) --size $* $@ $(DEV_FILES)

clean:
	$(RM) mpm80-dual.img mpmdual.cfg mac80.com
	$(RM) $(OS_IMGS) $(DEV_IMGS)
