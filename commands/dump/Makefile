TOOLS=dump.prl
TNYLPO=tnylpo

.PHONY: all check clean
.DELETE_ON_ERROR:
all: $(TOOLS)

RMAC=$(TNYLPO) ../../dev/rmac80.com
LINK80=$(TNYLPO) ../../dev/link80.com

%.rel: %.asm Makefile
	$(RM) $@
	$(RMAC) $*
	test -s $@
	! LC_ALL=C grep -aEq '^[A-Z?][[:space:]0-9A-F]' $*.prn

dump.prl: dump.rel extrn.rel
	$(RM) $@
	# LINK treats readable stdin (including EOF) as a user abort.
	mkfifo $@.in
	trap '$(RM) $@.in' 0; $(LINK80) 'dump,extrn[op]' <> $@.in
	test -s $@

check: all

clean:
	$(RM) $(TOOLS) *.prn *.sym *.ref *.rel *.prl.in
