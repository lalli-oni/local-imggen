---
model: Boogu-Image 0.1 Turbo 10B and Edit-Turbo (Q4 GGUF; fp8 fails on tulu)
presets: boogu_q4, boogu_edit_q4, boogu, boogu_edit
---
# Prompting Boogu-Image 0.1

Turbo and Edit-Turbo (`boogu_q4`, `boogu_edit_q4`) run 4 steps at cfg 1, so no negative; the fp8 `boogu_edit` runs 25 steps at cfg 3.5. Thinnest evidence of the four: one comparison round on the three fixed prompts, and the edit set.

## What we saw
- **Text is the strongest point**: "GAME ON" right in 4 of 4, marquees readable; some cabinet text still invented (tested, arcade, 4 seeds).
- **Polished, poster-like** look, less moody than qwen (tested, 3 scenes x 4 seeds).
- **Edits (Edit-Turbo, 2 seeds)**: wave, umbrella in the left hand, night sky and pixel art followed. "Surprised" reads shocked or angry because the eyebrows stay angry. **Side view failed** in both seeds (unchanged front view): ask for it another way before trusting it, or use qwen.
- Edit-Turbo's workflow is our guess from Boogu's code; wording advice may change once an official template exists.

## Where the wording lives
No Boogu-specific wording in config.toml; prompts and edit instructions come from the caller.

## Maker advice
None collected yet.

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-12-03 | six edit prompts, Edit-Turbo Q4 | 1-2 | 5 of 6 followed, side view failed |
