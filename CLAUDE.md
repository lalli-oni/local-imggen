# imagegen

Local image generation: ComfyUI (systemd service `comfyui`, http://127.0.0.1:8188) on an AMD RX 9070 XT
via ROCm 7.2 in WSL2 (Ubuntu 24.04). This repo is a thin driver around ComfyUI's HTTP API.

## Terms
Use the words in `docs/prompts.md` (prompt, main prompt, final prompt, preset, style, character; baseline and candidate
for A/B; "part" is the named piece below). Read it before adding prompt text or a new name for it, and keep it true when prompt assembly changes.

## Layout
- `config.toml`: ComfyUI URL, `output_dir` (Windows side, `/mnt/c/Users/lalli/Pictures/imagegen`), presets
- `workflows/*.json`: ComfyUI **API-format** workflows; string values `"{{key}}"` are filled from preset/args
- `imagegen.py`: core + `gen` CLI (`gen --help`, `gen presets`, `gen recent`, `gen set-wallpaper PATH`,
  `gen vary PATH [--mask M] [-s 0.4]` for img2img/inpaint, `--box x,y,w,h` = mask without a file (`gen mask` only writes it); `-p wallpaper_klein_lora|wallpaper_klein3_lora|klein3` inpaint with klein (`inpaint_workflow`, `inpaint_denoise`; #56: repaint a scene's stand-in as tulu), `gen edit PATH "instruction"` for instruction edits
  (FLUX.2 klein by default since the #40 bake-off, `EDIT_PRESET`; `-p kontext` / `-p qwen`), #169: `--ref IMG` (MCP `refs`) gives the edit a second image (a prop, rune, outfit, pose): the source is image 1, the refs images 2.., named in the instruction (`{images}` = "image 2"); a preset's `edit_ref_workflow` (klein, klein3: one ref, `edit_ref_max`; qwen: up to 15; others error) is used only when refs are given. It is for props, outfits and poses: a small symbol or lettering is only roughly copied (tulu: a thorn rune right 1 of 6 times), so don't expect it to fix text, `gen cutout PATH [--clean]` for background removal,
  `gen bakeoff PATH "instr"...` (bakeoff.py: same edits through several edit presets, time/VRAM/RAM, one sheet;
  `--steps klein=4/8/16,qwen=25` (#107, edit and `--t2i` alike: a column per step count, `klein@8`);
  `--t2i "fresh prompt"... [--ref IMG --ref-prompt "scene"...]` compares text-to-image models, #51: fresh prompts from text,
  and the ref test through each preset's edit_workflow or its `ref_preset` (SDXL -> sdxl_ref, IP-Adapter); labels from `model`;
  the sheet is rewritten after every column and on Ctrl-C, `--rebuild FOLDER` for older stopped folders),
  `gen sweep "prompt" -p klein,qwen --steps 8,16 --cfg .. --guidance .. --lora-strength .. --style a,none --seeds N` (sweep.py, #17): the
  product of the axes you give several values, same prompt/seeds per cell, as a labelled grid on one sheet (run.json
  `sweep`: rows/cols/cells, images carry `column`; the template lays them out; `bakeoff._bake` runs it, so
  per-cell time/VRAM/RAM, a sheet after every cell, Ctrl-C keeps it). A preset without an input for a setting
  runs it once and skips the rest. >16 images needs `-y` / MCP `confirm`. MCP `sweep` (not in the tunnel allow-list),
  `gen sheet [RUN_DIR|DATE]` to rebuild contact sheets (default: latest run), `gen doctor` for a health check)
- Command names (agreed with Þór 2026-12-24; old ones keep working): `gen compare` (`compare()` in imagegen.py routes to
  sweep or bakeoff; `--edit IMG` = edit bake-off), `gen wallpaper today|preview|schedule|set` (over `daily` and
  `windows/daily-task.sh`; the scheduled task still runs `imagegen.py daily`), `gen edit --box|--mask` (over `vary`),
  `gen project draw`, `gen project asset add|keep|import` (= gen/promote/keep/import). Say "place" for where a scene happens.
- Prompt pieces (#180, `pieces.py`): a prompt built from several sources is a `Prompt` (a str with `.pieces`, each
  `{owner, from, text}`; build with `pieces.of/join/fill`, plain str ops lose them). run.json and sidecars record `pieces`
  (+ `cast_pieces`). Fixed wording is templates in config.toml (`[daily]`, `[daily.wording]`, `[bakeoff]`, `[stages.*]`),
  never text in code. An edit gets no preset suffix or default style; styles have no negative text.
- Styles (#10): `[styles.NAME]` in config.toml (`suffix`) is a look added after the preset
  suffix; a preset's `styles = [...]` is its default (the wallpaper presets: `synthwave`, the house style), and
  `generate(styles=[...])` / `gen --style NAME|none` / MCP `generate(styles=)` replace it (`[]` = none). Sidecars and
  run.json record `styles`; `gen vary` reuses the image's (none for sidecars from before #10). `gen styles`, MCP
  `list_styles`. A project snippet `"@NAME"` copies the style's prompt text (so the project versions it), so project
  passes and gen bakeoff pass `styles=[]`. `[daily] style`: style names ("" = the preset's) or a phrase of literal
  text; with a ref it goes into ref_prompt's {scene} (and `styles=[]`, its styles' post steps via `post=`), text-only
  presets get it from generate(). A style's `post = [...]` steps run after the preset's (`style_post`).
- Named parts (#175): `{name}` in a style's or preset's suffix, wording in `[styles.NAME.parts]` / `[presets.NAME.parts]`
  (synthwave: `interior`, `sky`; synthwave_open: `grid`). `gen`/`gen daily --part name="text"`, MCP `generate(parts=)` swap it for one run; `style` /
  `preset` swap the whole text; `gen sweep --part sky=default --part sky="..."` compares. A name two active pieces share
  needs `synthwave.sky`; unknown names fail before queueing. Sidecars/run.json record `parts`, `gen vary` reuses them
  with the image's styles. Read suffixes through `style_text`/`default_text`/`prompt_texts`, never `["suffix"]` raw.
- LoRA strength (#186): `gen --lora-strength` / MCP `generate(lora_strength=)` / sweep axis replace a LoRA preset's
  `lora_strength` for one run (0-2; text-to-image only, an error without a LoRA); run.json records `lora`, `lora_strength`.
- `crt` post step: the CRT/VHS look on a finished image, Pillow only (soft scanlines, blur, colour bleed, glow, warmth,
  vignette, #74: lines that follow brightness (`beam`), VHS `wobble`, `roll` bands, `noise` grain, lines bowed (`curve`)
  and stronger at the edges (`edge`), soft corners (`edge_blur`); knobs in `[crt]`, `CRT_DEFAULTS`, sizes per 1080 lines). Writes `<stem>-crt.png` and keeps the clean PNG;
  on a -crt.png it restarts from the clean one. `gen crt PATH... [--lines N ...]` re-tunes finished images.
  `retro_digital` uses it. `[daily] scenes_file` (#150, `scenes.toml`: directed tableaus written ahead by a Claude thread, win over themes, optional per-scene cast; the scene draws a distinct `hero` and the swap replaces it, tested on tulu); the synthwave suffix no longer forces wood-panelled interiors. `[daily.props]` (category = [items]) + `props_per_day`: date-picked 80s items, one per
  category, added to the theme ("..., with X and Y in the scene"); run.json `daily.props`.
- `site/`: the public GitHub Pages site (`.github/workflows/pages.yml` publishes it on merge to main; static, no build).
  `index.html` = "How lil tulu is made", `compare/` = the model comparison (`data.json` holds the tables and text, `img/` the
  pictures). New comparison results go here as well as in `docs/model-comparison.md`. It is public and for strangers:
  no names, local paths or private runs (`tests/test_site.py`).
- `templates/contact_sheet.html`: the per-run `index.html` viewer (fit-all / size slider, A/B compare).
  Static, no build, opened via file://; `write_contact_sheet` inlines the run data as JSON.
- `mcp_server.py`: MCP tools (generate, get_job, vary, edit, cutout, doctor, list_presets, recent_runs, view_image, set_wallpaper,
  open_contact_sheet, project_* incl. project_rate/project_note, character_*)
- `projects.py`: creative projects (#22) behind `gen project new|list|status|set|gen|promote|keep` and the MCP
  `project_*` tools. `<output_dir>/projects/<slug>/project.json` holds the state (prompt, snippets, params,
  palette, refs), a version per change, named assets with history, and passes (tagged `gen` runs).
  Assets go stale when a later version changes prompt/negative/snippets/palette/refs.
  #46: projects also hold `docs` (.md/.txt, `project_doc`) and `cast` (shared characters); `gen project import`
  brings in a folder (images -> assets, docs; dry run unless --yes). Assets record `shows` {character: version}.
- `characters.py`: shared characters behind `gen char new|list|status|set` and the MCP `character_*` tools.
  `<output_dir>/characters/<name>/character.json` (description, palette, refs, versions). Passes put the cast's
  descriptions first; a character change stales the assets that show it in every project (unless pinned).
  #180: `features` (named by a LoRA preset: its `character` + `trigger` keys lead the prompt) and `keep` (what a ref
  redraw loses, `[daily] ref_prompt`'s `{keep}`) are optional prompt wording; changing them stales nothing.
  `gen char new tulu --from-project tulu` moves a single-subject project into a character without staling.
- `boards.py`: the board (#7) is the project's triage view, not a separate object. `board.json` next to
  project.json holds pick/maybe/reject ratings and notes per image (key: path relative to output_dir; images
  are addressed as `P:N`, pass P image N) plus a log; rating never makes a project version. `projects.save()`
  rebuilds `<project>/index.html` from `templates/board.html` (passes grouped by version, History popup; buttons copy the
  `gen project rate|note` command). `gen project rate|note|board`, MCP `project_rate`/`project_note`;
  `project_get` returns `board` and the ratings/notes in `new_since_last_look`.
- `lora_dataset.py` + `docs/lora-training.md` + `training/check.sh` (#134): `gen project dataset SLUG [--trigger W] [--ratings pick,maybe]
  [--captions prompt|trigger] [--out DIR] [--force]` copies the board's picked images to `<project>/lora-dataset/` as NN.png + NN.txt
  (caption: trigger + what the pass asked for, or the image's board note; polish images need a note) + dataset.json, one folder for every trainer. `training/check.sh` is a
  read-only report of what is installed before any trainer is; `training/setup-ai-toolkit.sh` (opt-in, y/N) copies ~/venvs/comfy to
  ~/venvs/lora-train and installs ostris/ai-toolkit there with the torch family frozen (never touches ~/venvs/comfy). The method (smoke run, one LoRA per model, single vs mixed) is in the doc;
  nothing installs a trainer unless Þór runs the script.
- `stages.py`: character stages (#68, v1; process in `docs/character-stages.md`): a character's `state.stage`
  (explore/converge/polish, `gen char set NAME --stage S`, stales nothing); a project works in its first cast
  character's stage. `run_stage` makes a pass the way `[stages.*]` in config.toml says (mode text/edit/img2img,
  preset, count, `instruction` with `{text}`, `ideas` = one per image via `generate(prompts=...)`, `needs_text`),
  editing the selected board image (`source` P:N/path/CHAR:REF) or the character's first ref; `projects.record_pass`
  records stage/source/text. `gen project gen SLUG --stage S -p qwen` runs one pass with another preset (#134; the config is not changed). The board gets a stage row (stage menu, one button per stage) and a "ref" button per card.
  Not built yet: poses, variants, base-version staleness for them (see #68).
- `boardserve.py`: `gen board serve [SLUG] [--port 8190] [--open]` (#55): the same board.html served on 127.0.0.1
  (stdlib http.server) with `"live": true`, so a click selects a card and buttons and keys (arrows, 1/2/3/0, n, o) rate and note via `/api/projects/<slug>/...`,
  "Generate 4 more" runs `projects.run_pass` (one job at a time), and the page polls `stamp` (project.json + board.json
  mtimes) to re-render on any change. Serves only images/.html under output_dir; POSTs must be same-origin JSON.
- `appserve.py` + `app/` (#82): the viewer app.  Design (#137): `docs/dream-realm.md`, tokens only in `app/src/app.css`. `gen app serve [--port 8191] [--open]` is a JSON API (read-only except #136: POST `rate`/`note` on a project, through boardserve's code, so the project page's Pick/Maybe/Reject buttons and the viewer's review mode (1/2/3, arrows, shift+arrows compare) write board.json; everything else is 405)
  (`/api/overview|projects[/SLUG]|characters[/NAME]|runs[/DATE/RUN]|wallpapers|prompts|live`, images under `/files/`)
  built on boardserve.Handler (same Host check and output_dir file rules), and serves the SvelteKit PWA from
  `app/build` (SPA fallback). `app/` is SvelteKit 2 + Svelte 5 + TS (adapter-static, own service worker; pinned devDeps,
  Node only to build: `cd app && npm ci && npm run build`, `npm run dev` proxies to :8191, `npm run check`).
  Types for every endpoint live in `app/src/lib/api.ts`: change them with appserve.py. Run summaries are cached per
  run.json mtime (`RunIndex`). #156: the Live page + banner (`/live`, `LiveBar.svelte`, polls `/api/live`): each `generate()` writes
  `<output_dir>/.live/<pid>-N.json` (`livestate.py`: stage, sampler step, images done; a heartbeat, removed at the end, dead or
  stale files ignored) because ComfyUI only sends progress events to the client that queued the job; the API adds ComfyUI's
  `/queue` and VRAM/RAM. Read-only, no cancel. #99: `/api/prompts` + the Prompts page (`prompts_overview`): daily themes with
  how often each was used, props, styles, preset suffixes, daily templates, stage instructions, character and project
  prompts, read-only, with a filter box; one page, no editing yet. #100: the Projects and Characters lists have search, sort, status/stage/cast/project filters with counts, removable chips and a clear-all, all in the URL query string (`app/src/lib/filter.ts`, client-side on the list the API sends; `npm test` runs its unit tests with node). Tests: test_appserve.py, test_app_browser.py (needs the build; CI builds it), test_app_unit.py.
- `daily.py`: `gen daily` (#3): picks the day's theme from `[daily]` in config.toml (a date-seeded pick among themes
  not used by past daily runs in `no_repeat_days`; `[daily.dates]` ("MM-DD" or "YYYY-MM-DD"), `[daily.months]`, `[daily.weekdays]` replace them, most specific first), puts the `cast` characters' descriptions
  first, runs the preset, sets the first image as wallpaper. Default preset `wallpaper_cast` (#52, scene first: Qwen draws the theme
  with a stand-in per cast character (`stand_in`, "on the left"...), then a Qwen edit replaces each with the character from its ref
  (`[daily] ref`: one or a list, default each cast character's first ref; `scene_prompt`/`cast_prompt` templates, `cast_prompts()`).
  `wallpaper_ref` (edit-only, #51) still works: the first ref drawn into a scene at 16:9 + 4x upscale, text from `ref_prompt`. Failures leave the wallpaper alone; every attempt
  adds a line to `<output_dir>/daily.log`. `gen daily --show [--date D]` previews.
  MCP `daily_test` (also on the tunnel, #182): `test_run`, never sets the wallpaper; run.json `daily.test` keeps it out of the
  no-repeat history, and the app treats it as a plain run (no wallpaper, no theme use).
  #114: `generate()` holds Windows awake (`keep_awake()`: a powershell.exe with SetThreadExecutionState, released when it ends; `keep_awake = false` in config.toml or `IMAGEGEN_KEEP_AWAKE=0` turns it off); `daily-task.sh on --wake` adds -WakeToRun (opt-in).
  `windows/daily-task.sh on [--at HH:MM] [--wake]|off|status|run`: the Windows scheduled task (user-level, logged-on only,
  start-when-available) that runs it via `conhost --headless wsl.exe ... imagegen.py daily`.
- `progress.py`: live progress for `generate()` (#61): `describe` (the preset header line: models, passes, steps,
  sizes), and on a TTY (`IMAGEGEN_PROGRESS=0|1` overrides) `Progress`, a block redrawn in place from `Events.listeners`
  (stages done/running/pending, sampler step, ETA from the preset's past run.json timings, VRAM/RAM bars from
  /system_stats). `imagegen.log()` prints above it while `_LIVE` is set. Imports nothing from imagegen.
- `tunnel.py` (#71, a stopgap until project threads can use trusted devices): `gen tunnel`, started by hand on tulu,
  serves an allow-list of the MCP tools (`TOOLS`: render + read, plus creating, passes, votes and notes, and project/character edits (`GATED`, #151: project_update/promote/keep, character_update) that refuse unless a human ticked that one project's/character's checkbox in the viewer app on tulu (#153; `tunlocks.py`, locked by default, a file outside output_dir read per call, tick accepted only from the app's own page on localhost; `gen tunnel locks|lock`); image paths only inside output_dir, `LIMITS`) on
  127.0.0.1 behind a fresh bearer token and a cloudflared quick tunnel; logs every request, Ctrl-C/idle/20 bad
  requests close it. A thread with the URL + token from Þór's message runs `python tunnel.py tools|call TOOL '{json}'`
  (images saved, paths printed); without them, copy-paste commands as before. Never store the token. Threat model,
  CVE notes and removal: `docs/tunnel.md`. `tunnel-cloudflared.sh install|status|remove`: pinned, sha256-checked binary.
- `doctor.py`: read-only health checks behind `gen doctor` and the MCP `doctor` tool
  (warns when /dev/dxg is missing in WSL, the "No HIP GPUs" restart loop after a driver update: `wsl --shutdown`)
  (warns when the limits are off while the wallpaper/daily presets use Qwen, `HEAVY_UNETS`)
- `comfy/`: opt-in resource limits for the comfyui service, **off by default**. `comfy/limits.sh on|off|status`
  installs/removes `/etc/systemd/system/comfyui.service.d/zz-imagegen-limits.conf` built from `comfyui-args`
  (extra CLI flags) + `limits.conf` (Nice/CPUWeight/IOWeight, #83: `PYTORCH_HIP_ALLOC_CONF=expandable_segments:True` against ROCm alloc crashes, soft `MemoryHigh=21G`; `--reserve-vram 3`; the Qwen workflows decode with `VAEDecodeTiled`). on/off restarts comfyui (sudo) after a y/N prompt
  that warns if a job is running (`-y` skips it; no terminal = no).
  `update.sh` runs `comfy/install.sh` on comfy/ changes, which re-applies only if limits are already on.
  It applies steps from the last applied commit (`.git/imagegen-applied`), so a manual `git pull` is still caught; `--since REV` overrides.
- `windows/install-wslconfig.sh`: writes `%USERPROFILE%\.wslconfig` (cores/RAM for WSL). Manual, never overwrites,
  always-on once applied (needs `wsl --shutdown`), so it is not part of the on/off toggle.
- `models/*.sh`: opt-in downloads (ask y/N, resumable, sha256) into `~/comfyui/models`, sharing `models/_fetch.sh`:
  `flux-kontext.sh` (~17.7 GB), `flux2-klein.sh` (~11.9 GB), `dreamshaper-xl-lightning.sh` (~6.9 GB, SDXL finetune), `ipadapter-sdxl.sh` (~3.4 GB; the ComfyUI_IPAdapter_plus node is a manual git clone), `qwen-image-2.1.sh` (~30 GB, bf16: no int8, it renders
  black on gfx1201). `flux3-klein.sh` (~20 GB, #95: FLUX 3 Image Klein 5.6B bf16 + Qwen3-VL-4B encoder, preset `klein3`; GATED: accept the licence on
  Hugging Face; `_fetch.sh` reads a read token from `$HF_TOKEN`, `$HF_TOKEN_PATH`, `$HF_HOME/token` or `~/.cache/huggingface/token`; no
  fp8 build exists, the int8-convrot/nvfp4 files are skipped). `hidream-o1.sh` (~8.1 GB, #125: HiDream-O1-Image 8B fp8, one checkpoint, MIT, public; preset `hidream`, comparison only; the preset keys
  `no_default_modes` (no SDXL img2img/inpaint graphs) and `edit_multiple` (edit size rounded to 32)). `boogu-image.sh` (~20 GB, #127: Boogu-Image-0.1 Turbo t2i `boogu` + Edit `boogu_edit`, fp8, Apache 2.0, not gated, shares qwen_lite's encoder and Kontext's `ae.safetensors`; Edit-Turbo has no fp8 file). `boogu-gguf.sh` (~13.7 GB, #127: the same as 4-bit GGUF, presets `boogu_q4` + `boogu_edit_q4` (Edit-Turbo); needs the ComfyUI-GGUF custom node, a manual `git clone`; fp8 Boogu swapped tulu's RAM full and gave black frames). `qwen3vl-8b-fp8.sh` (~10.6 GB): the fp8 text encoder for `qwen_lite` (bf16's 16 GB swapped WSL and stalled Windows). A preset's `download` key names its script; `gen doctor` shows those models (and nodes only
  they use) as warn while missing. Never run automatically.
- `test.sh` + `tests/`: the test suite (see Testing below). `requirements-dev.txt` / `requirements-browser.txt`
  hold test-only deps; CI runs it on every PR (`.github/workflows/test.yml`).
- `.claude/agents/image-judge.md` + `docs/judging.md` (#113): a read-only Sonnet subagent that scores generated images
  (artifacts with severity 1-3, instruction following, character and style match) as JSON. Advisory only, nothing automatic
  uses it. Ask "judge these images" and give paths, prompt, style and ref; it has only `Read` and is told to judge only the paths given (private runs; scoping is by instruction).
- `docs/prompting/` (#113): per-model prompt guides (klein, klein3, qwen, boogu, lora) with an evidence label per line
  (tested/seen/unconfirmed/maker) and an A/B log. **Before writing or changing a prompt, style, suffix or edit instruction, read the guide
  for the preset's model; before you finish, add what you learned** (one wording change at a time, same seeds, one log row; see its README).
  `tests/test_prompt_guides.py` checks the guides name real presets.
- `setup.sh`: idempotent setup (venv `~/venvs/imagegen`, `gen` wrapper, upscaler + rembg models)

## Rules
- Never `pip install` into `~/venvs/comfy` without excluding torch/torchvision/torchaudio/triton:
  it holds AMD's ROCm wheels and a generic torch would replace them.
- Models: `~/comfyui/models/{checkpoints,upscale_models,...}`.
- Adding a preset = new `[presets.x]` table in config.toml (+ a workflow JSON if the graph differs).
  Every `{{key}}` in the workflow must be a preset key, or one of: seed, cast_seed (a second sampler's seed, `cast_seed()`), prompt, negative, checkpoint,
  and for img2img/inpaint workflows also image, mask, denoise (width/height then come from the source).
  A preset picks those graphs with `img2img_workflow` / `inpaint_workflow` (defaults: sdxl_img2img.json, sdxl_inpaint.json).
  Post steps (`post = [...]`, see `POST` in imagegen.py) run on each output in order: `remove_bg`, then the
  optional `keep_largest` (drop stray shapes) and `trim` (crop + centre on a square of the shorter side); the last two rewrite the
  transparent PNG in place and skip images without transparency.
  An edit preset has `edit_workflow` (gets image, width/height; no checkpoint/negative); without `workflow` it is edit-only.
  A cast preset (#52, `wallpaper_cast`) has a `workflow` with one LoadImage `"{{ref}}"`: `generate(refs=[...], cast_prompt=)` /
  `gen --ref IMG --cast-prompt` / MCP `generate(refs=)`; `expand_refs` clones that node per ref and its `images.image_K` input
  (K, K+1, ...), `cast_prompt` (preset key, `{images}` = "image 2".."images 2 and 3") fills `{{cast_prompt}}`. A SaveImage with
  `filename_prefix = "imagegen-scene"` (`SCENE_PREFIX`) is a by-product: saved as `NN-seedS-scene.png` (sidecar/result `scene`),
  never in `images`, not checked for black. Refs are saved as `ref-N.png`; the sheet shows refs and scenes as input cards.
  `ref_canvas = [w, h]` fits the source onto a canvas of its corner colour first (Qwen edits draw at the source's
  aspect; any other latent size gave a blank image), used by `wallpaper_ref` for 16:9 from a portrait ref.
  A preset with `unet` (Flux/Qwen diffusion model) gets no default img2img/inpaint graph (`imagegen.mode_workflow`).
  steps/cfg/guidance/negative the chosen workflow has no `{{key}}` for are ignored with a note on stderr
  (`gen vary` on a klein/qwen image falls back to draft unless -p is given).
- Outputs: `<output_dir>/<YYYY-MM-DD>/<HHMMSS>-<preset>-<slug>/` with PNGs, per-image JSON sidecars
  (prompt, seed, params, timing), `run.json` and `index.html` contact sheet.
- Waiting (#51): a /history poll that times out means ComfyUI is busy (swapping), not gone: `wait_entry` waits up to `JOB_TIMEOUT`; only refused/reset connections give up after `DOWN_LIMIT` (90s).
  When a `generate` stops (error, timeout, Ctrl-C), `Comfy.cancel` deletes its queued jobs and interrupts the running one; `gen bakeoff` refuses to start while ComfyUI is busy (`Comfy.busy`).
  No websocket frame at all for `HANG_AFTER` (20 min, `Events.idle`) while a job is unfinished = ComfyUI's worker is dead (an HSA alloc failure did that): stop with the restart command.
- Blank images (#51): a job whose PNG is all black (`is_blank`: Qwen NaNs under memory pressure) is queued again
  with the same seed (`BLANK_RETRIES`), at the front of the queue and with an `imagegen_retry` input on the seed node
  (`_uncached`: ComfyUI ignores it when running but its cache would otherwise return the black image). One still black
  is kept with `"blank": true` (result + sidecar); `gen daily` and `gen --wallpaper` only set a non-blank image
  (all blank = fail, wallpaper unchanged). Fake: `comfy.blank_jobs = N` (the first N jobs queued), `comfy.front`.
- Timing (#2): `Events` in imagegen.py listens on ComfyUI's `/ws` (stdlib websocket client) and `job_timing`
  turns the `executing` events into `<stage>_s` seconds (stages from the node class, `STAGES`). Without the
  socket it falls back to `/history` timestamps (queue_s and comfy_s only). `run.json` `timing.summary` is the
  one-line breakdown that `gen`, the MCP result and the contact sheet show.
- Debug: `gen --debug ...` (any command; or `IMAGEGEN_DEBUG=1`) saves the submitted `workflow.json` in each run and a `debug` block in run.json (workflow file, scalar params, ComfyUI/PyTorch/Python versions). Off by default.
- Logs: `journalctl -u comfyui -f`.

## Issue labels
Every issue gets exactly one **area** label (two at most if it truly spans two) and one **type** label; a PR gets
the same area as the issue it closes. Check `gh api repos/lalli-oni/local-imggen/labels` before inventing a new one.
- Area: `area:tunnel`, `area:viewer-app`, `area:projects` (boards, characters, stages), `area:wallpaper` (daily,
  scene/cast, detailer), `area:models` (model choice and comparisons), `area:icons`, `area:references` (cloud refs,
  extension), `area:cli` (gen, MCP, doctor, infra).
- Type: `bug`, `enhancement`, `research` (compare and decide), `perf`, `chore`.
- Filter by area to see a component's open work. A GitHub Project board (Status column) is kept by Þór on top of these.

## Testing
Run `./test.sh` before every push (any args go to pytest, e.g. `./test.sh -k projects -x`). It needs no tulu,
GPU or ComfyUI: the first run makes `.venv-test/` from requirements-dev.txt, and every test is isolated
(temp output_dir, IMAGEGEN_COMFY_URL on a closed port, rembg stubbed, `tests/stubs/` first on PATH).
Cloud sessions also run the contact sheet in Chromium (`/opt/pw-browsers`); elsewhere add `--browser`.
The autouse `fast_polls` fixture (conftest.py) shrinks the client's waits (`POLL_EVERY`, `RETRY_EVERY`, bake-off
`SETTLE_STEP`) so a full run takes about 2 minutes (#72). A test about the waiting itself must set them again.

What's there to reuse, instead of building a one-off setup:
- `comfy` fixture (`tests/fake_comfy.py`): a fake ComfyUI HTTP server with canned PNGs. Inspect `comfy.workflows()`,
  `comfy.uploads`; switch on `reject`, `fail_jobs`, `no_gpu`, `delay` (slow jobs), `queue_running/pending`, `running_ids`, `blank_jobs`;
  cancels land in `deleted`, `cleared`, `interrupts`.
  It also plays the websocket events per node: `node_s` (seconds per class_type), `cached`, `ws = False`.
- `make_run` (a finished run folder: PNGs, sidecars, run.json), `make_image`, `out_dir`, `fake_rembg`, `stub_calls()`
  (what the fake wslpath/powershell.exe/explorer.exe/systemctl/sudo were called with).
- Shell scripts: `tests/shell_helpers.run_script()` runs a script with no terminal (y/N prompts read "no")
  or with `answer="y"` on a pseudo-terminal. See `test_limits_sh.py` (fake systemd drop-in dir) and
  `test_update_sh.py` (scratch git remote, PRs landed as GitHub-style merge commits).

How a thread tests a change:
1. Write the test plan first: what could break, and which of it the suite can check.
2. Add or update tests for new code and for each bug fixed, in the same PR. Extend the fakes rather than
   mocking around them (e.g. a new ComfyUI endpoint goes into fake_comfy.py).
3. `./test.sh` green, and CI green on the PR.
4. Test by hand only what can't reasonably be automated, and list it in the PR under "Needs a check on tulu"
   for Þór: image quality and model output on the real GPU, timings/VRAM, real systemd/sudo/WSL behaviour,
   Windows integration (wallpaper, explorer, toasts), the Claude desktop app picking up MCP changes.
