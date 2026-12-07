# Design Tokens

## Canvas
- 16:9
- 1920×1080 logical design space
- 60px safe interior padding

## Palette

```text
Canvas Dark       #0F172A / #0B1026
Electric Blue     #3B82F6
Emerald           #10B981 / #2DD4BF
Warning Coral     #F87171
Card Slate        #151A3A / #1E293B
Border            #2A3163
Body              #CBD5E1 / #C9CDE3
White             #FFFFFF / #F4F5FA
```

Coral is reserved for risk, broken states, and unverified data.

## Typography

- Title: Arial Black or Poppins; 36–56px equivalent
- Card heading: 32–36px
- Body: 20–28px
- Hero number: 104–120px
- Minimum: 24px except code / tabular subtext where 20px is deliberately required

Use sentence case for titles.

## Design principle

Design strictly serves the argument.

Tokens are defaults, not a substitute for composition.

## Silver & Slate Profile (`silver-slate`)

Near-monochrome editorial theme for 16:9 widescreen (`13.33" × 7.5"`, `0.6"` margins), editable in PowerPoint and Google Slides.

### Palette
- Canvas: `#15171F` (with soft glow and faint silver curve lines in one corner)
- Cards: `#232633` with `#3E4356` border
- Darker band: `#2E3242`
- Text: headers `#F2F3F7`, body `#C2C6D3`, muted `#8A8FA3`
- Accent ("this works"): periwinkle `#8E96E8`
- Silver focus: gradient `#F4F5F9 -> #C9CDD8 -> #8F94A8` with dark text (max **one** focus element per slide: the thing the title is about)
- Problem only: coral `#F26B5B` (**hold back until the story's Turn**)

### Strict Type Scale (`pt` — never shrink below `14pt`; cut words or split slide instead)
- Slide headers: `30pt`
- Subheads & key callouts: `26pt`
- Body text & card titles: `16pt`
- Floor (labels, captions, code, table cells): `14pt`
- Giant statement numbers (`16 s`, `1 week`, `4–5 weeks`): `40–96pt`

### Fonts & Chrome
- `Arial`: headers and body
- `Courier New`: code, commands, file names, mono labels
- `Cambria` (serif): cover title, hero numbers, statement slides only
- Chrome: top-right 3-act tracker pills (current act filled in silver), bottom-right slide number; **no** eyebrow labels, confidentiality footers, or accent stripes.
