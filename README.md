# Aarpotech1 Migration Life Bolt — The Linux Migration Package

**By AArpotech1.**

It saved the day. The one package that moves a person to Linux with
everything they own accounted for — and keeps the machine in shape after
they land.

## The lineup

- **Data survey** — know where your data is. A read-only map of every
  document, picture, song, video, download, browser profile and mail
  store, with a migration manifest. Nothing moves until you say so.
- **Compression** — Sub-Zero: read-only volume and partition snapshots
  with verified compression (LVM, Btrfs, ZFS and plain partitions),
  split-volume archives, disk-layout capture, SHA-256 manifest and
  receipt. Reference test drive: a standard 100 GB hard drive.
- **The Diagnostic Center** — Wildfire: system diagnostics, desktop
  health checks, driver diagnostics, the digitiser record store, the
  fleet agent and verified 7-Zip data packing.
- **Defrag and dedup** — measured extent analysis with a safe defrag
  plan, and a duplicate finder that hard-links copies (dry-run first).
- **The sector scanner** — sector-by-sector inspection in the SpinRite
  tradition, with the visual sector map: see the hard drive, see the
  sectors.
- **Drive health** (`aarpotech1 health`) — the OmniDiag Storage library
  spliced in (its own version, under `vendor/omnidiag-storage/`): a
  drive's vital signs — temperature, power-on hours, errors, wear and
  a healthy verdict — with short and extended self-tests at your word.
- **The partition maker** — make your own size for the partition:
  the plan prints first, a real run needs root and refuses any mounted
  disk.
- **RAM Defrag** — the kernel's own memory compaction, measured first
  in the buddyinfo report, applied only at your word.
- **CPU Throttle** — read every core's speed and governor; cap the top
  speed to cool a hot machine or stretch a battery. Plan first, root to
  apply.
- **The Cookie Cutter** — cuts out cookies, caches and junk and dumps
  it all in the Recycle Bin: listed, counted, restorable. Nothing is
  hard-deleted.
- **Independent updater** — the Life Bolt updates itself: it reads its
  update feed, verifies the SHA-256 of the new package before anything
  installs, and rebuilds on update. A hash that does not match is
  refused, always.

People run more than a gigabyte — Sub-Zero gives them the terabyte
they need. Turn your low end system to a high end system — with
adjustable sizes.

## Commands

```
aarpotech1 survey [--root DIR] [--out migration-manifest.json]
aarpotech1 pack ...        # Sub-Zero compression and snapshots
aarpotech1 diagnose ...    # the Diagnostic Center (Wildfire)
aarpotech1 defrag ...      # defrag and dedup
aarpotech1 sectors ...     # the sector scanner and map
aarpotech1 ram [--drop-caches] [--apply]
aarpotech1 cpu [--cap MHZ] [--governor NAME] [--apply]
aarpotech1 clean [--apply]
aarpotech1 update --feed FEED.json [--apply]
aarpotech1 selftest
```

Install, update and rebuild — the house technique: every package is
made to build on update, rebuild on install and update.

## Papers

FCC notice in `FCC-NOTICE.txt`. Every maker and every organ is thanked
in `CREDITS.txt`, per the house acknowledgment law.
