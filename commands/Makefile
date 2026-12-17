SUBDIRS=abort asm80 cls console dform dir dskreset dump ed edix era eraq hdmaint help80 hexcom more mpmstat pip printer prlcom rdt ren sched sdir set show spool stat stopsplr submit tod type user ver80

all check clean:
	set -e; for d in $(SUBDIRS); do $(MAKE) -C $$d $@; done

.PHONY: all check clean
