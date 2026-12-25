# Handoff: download the model archive

You are an agent with shell access to the operator's Mac. Your job is to get
the pared-down model archive (about 1,445 GB) downloaded and hash-verified on
the NAS, then report what happened. The list of models is already decided and
committed; do not add, swap or re-rank models.

## Read first

1. `AGENTS.md` (hard rules: nothing personal in the repo, no secrets, verify by
   hash, no Docker socket mounts).
2. `local/AGENTS.local.md` on this machine, if it exists. It holds what this
   document deliberately does not: the NAS address, how to reach it, the real
   dataset paths, and how compose stacks are deployed there. If it is missing or
   does not say how to reach the NAS, stop and ask the operator.
3. `SPEC.md` section 7.3 for the model list and the reasons behind it.

## Starting state

- The work is on branch `claude/bold-einstein-7sseuz`. It is not merged. Fetch
  and check out that branch (or ask the operator to merge it first).
- `fetch/build_lists.py` holds the pinned model list. `python3 build_lists.py
  models` rebuilds only the models list. A dry run on 2026-12-25 matched every
  entry: 386 files, 1,445 GB, every weight file with a sha256.
- `stack/bulk.compose.yaml` runs aria2 over the lists, capped at 40 MB/s, with
  hash checks and resume. `BULK_LISTS=models` makes it run the models list only.
- Nothing has been downloaded by the session that wrote this. Earlier runs may
  already have put some models (and the library) on the NAS.
- Not tested: the `BULK_LISTS` change was only rendered with `docker compose
  config`, never run. The library and maps halves of the list script were not
  run. No model has been loaded on any machine.

## What gets downloaded

| For | Models | Size |
|---|---|---|
| PC (16 GB GPU + 32 GB RAM) | gpt-oss-20b, Qwen4-35B-A3B Q4, Qwen4 abliterated, Gemma 4 12B | 92 GB |
| 64 GB Mac | Qwen4-35B-A3B Q6, Muse Glimmer 1.5 30B, Qwen3.8-27B | 112 GB |
| 256 GB Mac | MiniMax-M3.1-Flash, GLM-5.3-Flash abliterated | 397 GB |
| Archive only | DeepSeek V4.1 Flash 1214, Q8_0 | 516 GB |
| Image, video, 3D | Ming-Image, Z-Image-Turbo, LTX-2.5, Wan 2.2, TRELLIS.2, Hunyuan3D-2.1 | 233 GB |
| Specialists and phone | speech, medical, OCR, embeddings, translation, phone models | 96 GB |

`fetch/lists/summary.txt` is the authority once you rebuild it.

## Steps

### 1. Check space before anything else

On the NAS, find the free space and quota of the models dataset (`MODELS_DIR`
in `stack/.env`). You need room for what is still missing plus about 600 GB of
headroom. `SPEC.md` now asks for a 2.2 T models quota.

**Stop and ask** if the quota or free space is too small. Do not change a
quota, pool or dataset setting yourself.

### 2. Rebuild the models list

```
cd fetch && python3 build_lists.py models
```

It needs to reach `huggingface.co`. Read the printed summary:

- Any `FAILED` or `NO MATCH` line means an upstream repo changed. Stop and
  report it; do not substitute another repo or uploader (rule 5).
- The total should be close to 1,445 GB.

### 3. Put the list where the stack reads it

Copy `fetch/lists/models.txt` to `$CONFIG_DIR/fetch/models.txt` on the NAS.
Leave any existing `library.txt` and `maps.txt` there alone.

### 4. Run the stack for models only

Start `stack/bulk.compose.yaml` with `BULK_LISTS=models`, the way
`local/AGENTS.local.md` says stacks are deployed. From a plain shell on the
NAS that is:

```
BULK_LISTS=models docker compose -f stack/bulk.compose.yaml up -d
```

**Do not run it without `BULK_LISTS=models`.** The default also replays the
library and maps lists, which could re-download about 900 GB.

Do not raise the speed cap. An uncapped run once knocked the modem offline.

### 5. Watch it

- Console output: `$LIBRARY_DIR/bulk-console.log`.
- aria2 log and unfinished-download session: `$CONFIG_DIR/fetch/models.log`
  and `models.session`.
- Expect roughly 10 hours for a full run. Files already present and complete
  are hash-checked and skipped.
- If it stops partway, start the stack again; it resumes.

Do not poll in a tight loop. Check every 20 to 30 minutes.

### 6. LTX-2.5 needs the operator

`Lightricks/LTX-2.5` is a gated repo, so its nine weight files will fail with
401 in the anonymous aria2 run. Everything else is ungated (checked
2026-12-25).

To finish it, the operator must accept the license on the model's Hugging Face
page and supply a token. Ask them; do not create accounts or accept licenses
yourself. Then download only the files `models.txt` lists for LTX-2.5, with the
token read from a git-ignored env file, and check each file's sha256 against
the `checksum=` line in `models.txt` before leaving it in place. Never print
the token or put it in the list file, a log or a commit.

If the operator does not want to do this now, leave LTX-2.5 out and say so in
the report.

### 7. Verify

The run is good when all of these hold:

- The console log ends with `models finished with exit 0`, or the only errors
  in `models.log` are the LTX-2.5 files.
- `models.session` lists nothing unfinished apart from LTX-2.5.
- Every folder in `summary.txt` exists under `$MODELS_DIR/models/` and its size
  matches the summary to within rounding.

For each model folder, write `SHA256SUMS` from the `checksum=` values in
`models.txt` (the layout in `SPEC.md` 7.3 expects it).

### 8. Old copies: list them, do not delete them

These may be on the NAS from earlier runs and are no longer in the list:

- `deepseek/DeepSeek-V4.1-Flash-1017` and any `UD-Q4_K_XL` files of the 1214
  release (replaced by Q8_0)
- `gemma/gemma-4-31B-it`, `gemma/gemma-4-26B-A4B-it`, `qwen/Qwen3.6-35B-A3B`
- `nvidia/Nemotron-3.5-Bolt-74B-A9B`, `nvidia/Nemotron-3.5-Super-VL-120B-A12B`
- `qwen/Qwen3.8-Flash-Next`

Report which exist and how much space each takes. **Delete nothing without the
operator saying so**, and never delete the 1017 DeepSeek folder until every
1214 Q8_0 shard has passed its hash check.

## Out of scope

- Writing `BRIEF.md` files. Those are written only after a model is loaded and
  measured on its target machine, never from research.
- Loading or benchmarking models, changing Open WebUI, touching the library or
  maps.
- Merging the branch or opening a pull request, unless the operator asks.

## Rules that bite here

- Real hostnames, addresses, paths and usernames stay in `local/` and
  `stack/.env`. Do not put them in commits, commit messages or this file.
- No tokens in the repo, logs or chat.
- If something upstream does not match this document, stop and report. Do not
  improvise a replacement source.

## Report back

Finish with a short report:

1. What downloaded and verified, with the total size on disk.
2. What failed or was skipped, with the exact error line.
3. LTX-2.5: done, or waiting on the operator.
4. Old copies found (step 8) and the space they hold.
5. Free space left in the models dataset.
6. Anything in this document that turned out to be wrong.
