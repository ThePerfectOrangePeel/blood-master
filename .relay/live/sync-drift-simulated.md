# SYNC_DELTA

- generated_at: 2027-01-01T07:30:19Z
- installed_version: `0.0.30`
- pinned_version: `0.0.29`
- mode: simulated drift (installed vs pinned 0.0.29)
- blood update --check: exit `0` (0 current/no rollout, 1 available, 2 error)
- update output: `blood 0.0.30 is up to date`
- official SKILL.md sha256: `ddf990fdcd3b6954d68ced200714067e38cd4de005b2ad1c4ba00a7b4b846565` (lines 239)
- matches pin: yes
- migrations/UPGRADE.md sha256: `6856a35c6454c07ebebc0080cb8b4a4d9e1be6e2612dde4388dda893c6404ce6`
- migrations/api-diff.txt sha256: `473cb3baf2f74785f944a80adedfd0ad52503e3d3a95dcf73db1f6bf545d41ae`
- guide/topics.tsv sha256: `5a29726fae8550145068e4b26d78aab5475964384826fb36b46e753eb0dfcf8e`

## Drift actions
- diff old pin vs installed: share/skill/SKILL.md, share/migrations/UPGRADE.md, api-diff.txt, guide/topics.tsv
### SKILL.md (first 14 diff lines)
### UPGRADE.md (first 14 diff lines)
### api-diff.txt (first 14 diff lines)
### topics.tsv (first 14 diff lines)
- dry-run rewrite (`--to 0.0.30 --from 0.0.29`):
  - `--- package.blood`
  - `+++ package.blood`
  - `@@ -1,4 +1,4 @@`
  - ` Package {`
  - `     name: "syncprobe"`
  - `-    toolchain: "0.0.29"`
  - `+    toolchain: "0.0.30"`
  - ` }`
  - `1 file would change. Nothing written (re-run with --apply).`
- run `BLOOD_TOOLCHAIN=local blood pkg update` and `blood load .` in a pinned project when the store format bumps
- update `.relay/upstream_pin.json` after reviewing the delta
