# HDMAINT for MP/M-80

HDMAINT prepares a Digital Research type DBh primary partition and installs
the boot code. Copy `CPM.SYS` separately. For a new disk, follow the
[installation steps](../../README.md#install-mpm-on-a-blank-hard-disk).

**Back up the entire disk before making changes.** Boot from floppy to edit
any hard disk. After a hard disk boot you can inspect and verify volumes.
The kernel blocks fixed-disk writes through the maintenance interface.

Enter the MP/M drive letter, with or without a colon. With two floppy
drives, the first hard disk is C: and the second is D:. The supplied
bootstrap expects the boot disk to be BIOS unit 80h.

HDMAINT reserves one drive at a time. Close files on that drive on both
consoles first. Type a menu number and press Enter. At the main menu,
`9` releases the drive and asks for another, and Enter exits. MP/M also
releases the reservation if the process is aborted. Every operation that
writes requires `YES` at the confirmation prompt.

## Create a partition

| Choice | Action |
| --- | --- |
| 1 | Initialize the system sectors, volume label and empty directory. |
| 2 | Also write and read back test patterns in the data area, assigning spare zones for failures. |
| 3 | Choose a starting cylinder before selecting 1 or 2. |

HDMAINT suggests the largest free range after cylinder zero. The minimum
is ten whole cylinders, including one for system sectors and one for spare
zones. The maximum depends on geometry, with up to 31.5 MiB for data and
directory. The disk must use 512-byte sectors, 1–16 heads and 16–63
sectors per track.

On a blank disk HDMAINT installs an MBR. On a partitioned disk it keeps
the existing bootstrap and leaves the active partition selected. If none
is active, it activates the new partition. It rejects overlapping entries,
protective GPT entries, multiple DBh partitions and unrecognized layouts.

The new partition entry is written last. Ctrl-C during surface testing
leaves the partition table unchanged. Data in the selected space may
already have been overwritten.

## Maintain an existing partition

| Choice | Action |
| --- | --- |
| 1 | Validate the label and read all partition sectors. Ctrl-C cancels. |
| 2 | Make the DBh partition the only active entry. |
| 3 | Delete the DBh entry. Files become inaccessible. |
| 4 | Refresh the partition boot code and loader, keeping the setup, label and files. |
| 5 | Replace the first 440 bytes of the MBR, including any custom boot manager. |
| 6 | Copy a readable 2 KiB data zone to a spare and update the replacement map. |
| 7 | Display the data range, spare usage and replacement map. |
| 8 | Select a bootable primary slot by number, 1–4. |

HDMAINT reads back each write. If a metadata update fails, it attempts
to restore the affected MBR, boot sectors or label from memory. If recovery
fails, restore the backup before booting from the disk.
