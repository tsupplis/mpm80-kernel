.PHONY: all check clean kernel commands
all: media
kernel commands:
	$(MAKE) -C $@ all
check: all
	$(MAKE) -C kernel check
	$(MAKE) -C commands check
	$(MAKE) -C kernel/rsp check
	python3 tests/mpm.py
	python3 tests/edit.py
	python3 tests/tools.py
	python3 tests/dual.py
	python3 tests/dform.py
	python3 tests/hdmaint.py
	python3 tests/ports.py
	python3 tests/files.py
	$(MAKE) -C tests/spin check
	python3 tests/slice.py
	python3 tests/clock.py
clean:
	$(MAKE) -C tests/spin clean
	$(MAKE) -C kernel clean
	$(MAKE) -C kernel/rsp clean
	$(MAKE) -C commands clean
	$(MAKE) -C media clean
	$(RM) $(OS_IMGS) $(DEV_IMGS) disks.zip disks.tmp.zip

SIZES = 320 720 1440
OS_IMGS = $(foreach s,$(SIZES),mpm80-$(s).img)
DEV_IMGS = $(foreach s,$(SIZES),mpm80-$(s)-dev.img)

.PHONY: media images dist test test-320 test-720 test-1440
media: kernel commands
	$(MAKE) -C media
	@dd if=media/mpm80-320.img bs=4096 count=1 2>/dev/null | cmp - commands/dform/boottrk.bin

images: media
	$(MAKE) $(OS_IMGS) $(DEV_IMGS)

$(addprefix media/,$(OS_IMGS) $(DEV_IMGS)): | media
	@test -s $@

$(OS_IMGS) $(DEV_IMGS): %: media/%
	cp $< $@

dist: images
	$(RM) disks.tmp.zip
	zip -q disks.tmp.zip $(OS_IMGS) $(DEV_IMGS) README.md BUILD.md patch.md LICENSE*.md tools/pack_floppy_order.py kernel/mpm.sys
	zip -qj disks.tmp.zip media/diskdefs media/mpm80.cfg media/mpm80
	mv disks.tmp.zip disks.zip

test: test-320
test-320 test-720 test-1440: test-%: media
	./media/mpm80 $*
