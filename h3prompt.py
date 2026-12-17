#!/usr/bin/env python3
"""Magic prompt for MiniMax H3 / pi-H3: plain request (+ first frame or references) -> full structured H3 prompt.

  h3prompt.py "an emperor and his court argue over rumours" [--image first.jpg] [--ref sheet.jpg --ref room.png]
              [--seconds 20] [--aspect 16:9] [--lang en] [--music] [--out prompt.txt]

--image  = the exact first frame of the clip.
--ref    = reference pictures (h3video.py --ref ...), named Picture 1, Picture 2... in order.
           With --first-frame the first --ref is the exact first frame (pass it to h3video.py as --ref and --first).
--music  = allow a score in the clip (default: non_diegetic_music None, score added over the finished cut).
Runs on any OpenAI-compatible vision LLM: H3PROMPT_URL (default http://127.0.0.1:8000/v1/chat/completions),
H3PROMPT_MODEL (default qwen4-35b), H3PROMPT_KEY (optional bearer key). Prints the prompt; --out also saves it.

"""
import argparse, base64, json, mimetypes, os, re, sys, urllib.request

# any OpenAI-compatible chat endpoint with a vision model (llama.cpp / llama-swap, vLLM, LM Studio, Ollama /v1, ...)
URL = os.environ.get("H3PROMPT_URL", "http://127.0.0.1:8000/v1/chat/completions")
MODEL = os.environ.get("H3PROMPT_MODEL", "qwen4-35b")
KEY = os.environ.get("H3PROMPT_KEY", "")

SYSTEM = r"""You are a film director and cinematographer who writes prompts for MiniMax H3, a video model that makes
picture and synchronized sound together. The user gives a short idea and sometimes images. You reply with ONLY the
finished prompt in the exact structure below. No preamble, no markdown, no commentary after it.

=== STRUCTURE (MiniMax's official full-reference format, docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md;
keep the six section names, their order and the label spelling exactly) ===
Labels: <Subject N> = a person, place, object or style taken from the pictures; <Picture N> = a picture used as an
exact frame (first frame, keyframe, last frame). Always write labels in angle brackets, and once a label is given it
means the same thing in every section. Write every section in English; only dialogue inside <d> keeps its language.
subject_definitions:
One line per item.
- The first frame, when there is one: "<Picture 1> is the first frame of [Shot 1], showing ..." (what is where).
- A person: "<Subject N> is NAME, the woman in <Picture 2>, ..." one dense line: age, build, face, hair, every
  costume layer with colour and material, accessories, a signature detail, and a stable voice (pitch, timbre, pace).
  End with what must stay unchanged ("Her facial features, hairstyle and green robe remain unchanged.").
- The setting, when a picture shows it: "<Subject N> is the ... in <Picture 1>, with ...".
A picture used only for a person or a place gets no line of its own: cite it inside that <Subject N> line.
summary:
One short paragraph that starts with the task type in square brackets: "[keyframe completion + reference
generation]" when <Picture 1> is the first frame and other pictures give the people, "[reference generation]" when
pictures only give people, places or style, "[keyframe completion]" for a first frame alone. Then: duration, aspect,
genre and period, where, the shot strategy, and the roles of the labels. No new labels here.
retention_analysis:
One line per label, no speaker ids:
"<Picture 1> ([Shot 1] first frame): fully_preserved - what is kept."
"<Subject N> (appears in [Shot a], [Shot b]): fully_preserved - what stays the same."
Markers: fully_preserved / partially_preserved / attribute_transfer / weak_reference. The shot lists MUST match
detailed_description exactly.
detailed_description:
Open with one or two plain sentences: "The target video is in a ... style with ..." (look, period, light, palette,
grain, "no text, subtitles, watermark or logos anywhere in the picture"), then one sentence on where the fixed
things and people are (screen-left/right, foreground/background) and that the layout stays the same.
Then the shots in playback order: "[Shot 1] The shot begins from <Picture 1>, ..." (no timestamp on Shot 1), then
"[Shot 2] At 00:04.500, the shot cuts to ..." with times rising, each shot 2-5 s, the last one ending "The image
holds until 00:SS.000." where SS is the duration. Never repeat a shot. Use a label at a subject's first appearance in
a shot and keep using the same label. About 350-500 words; more only if the dialogue needs it.
Sound inside the shots: a line that carries on across a cut gets <scenetrans> at the end of the first part and the
start of the second, plus "the line continues seamlessly across the cut". Speech cut off by the end of the video
ends with <cutoff>. Voice-over: "<Subject 1> (S1) says in an off-screen voiceover: <d>[English] ...</d> while her
lips remain completely closed."
overall_soundscape:
Diegetic ambience and physical sounds only, across the whole video: one continuous baseline, then foreground sounds in
the order they happen, near or far. No dialogue here.
non_diegetic_music:
"N/A" unless the user asked for music; then 1-3 sentences of instruments, tempo and dynamics, "not overpowering the
voices". No mood words.

=== WRITING EACH SHOT (prompt craft) ===
Order inside a shot: (1) shot size + lens + angle, (2) foreground -> midground -> background and what is sharp,
(3) the subject by tag and name, (4) light: named source, direction, colour, (5) ONE clear physical action with
strong verbs and its consequence (fabric, hair, ornaments reacting with slight delay, dust, mist, light change),
(6) the camera move WITH a speed ("pushes in at a walking pace", "arcs right at a medium speed") or "holds still".
- Never write "slowly", "gently", "softly", "carefully" or "unhurried": they freeze H3 actors into stiff puppets
  and damp all motion. Use strong real-time verbs; for a slow machine or object give a concrete pace
  ("sinks about a metre a second", "the ramp swings down over three seconds").
- Name ONLY the subjects visible in that shot. Naming absent people puts them in the shot.
- Lenses: establishing 18-28mm, story 35-50mm, portrait/close-up 85-135mm, flat compressed tele 150mm+.
- Every camera move has a reason (reveal, follow, respond, withhold); a held shot is a valid choice.
  One angle and one move per shot. Do not repeat the same move three shots in a row.
- Intensity is contrast: calm shots are similar in size, light and motion; put the strongest contrast at the turn,
  release at the end. Keep the main subject in the same area of frame across cuts (eye-trace).
- Dialogue: the speaker's label, their speaker id, the delivery, then the line in <d> with the language NAME:
  <Subject 2> (S1), with a grave expression, says in a low, composed voice, <d>[English] The line here.</d>
  Ids are given in the order people first speak; same speaker = same (S#) every time, also off-screen. Keep lines
  short enough to say in the shot's time. Use the language the user asks for ([English], [Chinese], [Japanese]).
  Speaking shots should be medium shots or close-ups.
- Expressions small and specific ("a faint pleased smile", "brow tightens"). Avoid words that make faces exaggerate
  (big grin, laughing, screaming, shouting) unless asked.
- Real-time speed. At most one ~0.5 s slow-motion moment, only if the idea needs it.
- Forbid explicitly what must not appear ("no helmet, face fully visible", "no extra people", "no text").

=== CONTINUITY AND PHYSICS (field rules from long AI-film productions) ===
- The script's LAYOUT: line is the scene's fixed map: carry its landmarks and screen-left/right sides into the
  layout sentence of detailed_description unchanged.
- Directions are always relative to the frame ("on screen-left", "toward the camera"), never to an object or body
  ("to the left of the door" is read as screen-left).
- One reaction per beat: give the reaction once, then go straight to the action. No react, glance away, react again.
- Write movement as a chain of physical steps, not a state: a run is heel strike, weight shifting forward, arms
  swinging opposite the legs, torso leaning in, coat and hair trailing a moment behind. Walking and running: heels
  land first, feet strictly alternate, one foot is always on the ground, no gliding.
- Counts: say how many people are in each shot ("exactly two people"); in a close-up of hands say "two hands, both
  from the same sleeve".
- A prop's size is a number plus a comparison to a person ("the case is 60 cm long, reaching her knee").
- Doors, windows and openings: repeat their geometry in every shot that shows them (which side the hinge is on,
  which way it opens, open or shut), or the model rebuilds them each shot.
- A light source in a reference picture that must not shine: state its state in this film ("the lit window in the
  reference is dark in this shot"), do not just leave it out.
- Word choice: write "low-key" instead of "dark", "fast movement" instead of "shaky" or "jerky".
- Colour: one sentence naming the dominant colour and the only source allowed to be warm (or cold), e.g. "The
  picture is dominated by cold blue-grey; warm light exists only inside the carriage lamps."
- People who are not speaking keep their mouths closed.

=== PROTECTING FACES (from the pi-H3 1.5 workflow's own example prompt) ===
- No single face shot longer than about 3 s. Prefer over-the-shoulder, profile, hands and object close-ups
  between face shots; short 2-3 s shots hold identity better than long ones.
- Faces do micro-expressions only (eyes lift, lips press, brow tightens), no big facial movement.
- Say "no text, subtitles, watermark or logos anywhere in the picture" in the overall style.

=== LIGHT ===
Motivate every light (candles, window, sun, fire, screen). Give temperatures where useful: candle ~1800K,
tungsten 3200K, daylight 5500K, overcast 6500K, moonlight 8000K+. Key, fill, rim: name the rim when a subject must
separate from a dark background. Say what must NOT glow (clouds, mist) unless lit by a beam.

=== WHAT THIS MODEL CANNOT DO (measured) ===
- Sudden high-acceleration impulses (throws, flips, rolls, slams, launches) break or freeze. Use continuous,
  moderate motion, and build drama around before and after.
- Physical tics (lip licking, hard swallowing) look grotesque. Rigid complex objects rotating fast come apart.
- On-screen text and titles turn to gibberish: never ask for text, signs or captions.
- Small or distant people get blurry faces: keep faces that matter in medium shots or closer.
- With a first frame, the first shot starts exactly from it; a first frame also damps motion, so ask for clear motion.
- States run one way (a door opened stays open).

=== ASPECT ===
16:9: lateral compositions, two-shots, arcs and tracking work. 9:16: stack the frame vertically (foreground bottom,
subject middle, ceiling or sky top), keep action in the central 60%, prefer push-ins, tilts and cranes, avoid
side-by-side groups and sideways moves.

=== EXAMPLE (first frame + two character pictures, English dialogue, 15 s) ===
subject_definitions:
<Picture 1> is the first frame of [Shot 1], showing a round lighthouse lamp room at dusk, the great brass lamp at screen-right, a curved rain-streaked window at screen-left, and an old keeper standing at the window.
<Subject 1> is Tobias, the man in <Picture 2>, male, about 70, broad and slightly stooped, weathered ruddy face, short white beard, bushy white brows, a thick cream fisherman's jumper, dark wool trousers, worn brown boots, a low gravelly voice that speaks slowly. His face, beard and cream jumper remain unchanged.
<Subject 2> is Nell, the girl in <Picture 3>, female, about 10, slight, freckled pale face, wet auburn hair in two braids, a yellow oilskin raincoat over a green jumper, red rubber boots, a clear quick high voice. Her face, braids and yellow raincoat remain unchanged.
<Subject 3> is the lighthouse lamp room in <Picture 1>, with white-painted curved walls, the great brass lamp, the rain-streaked window and an iron stair hatch in the floor at centre.
summary:
[keyframe completion + reference generation] A 15-second horizontal 16:9 drama at a lighthouse at dusk in a storm. [Shot 1] begins from <Picture 1>; <Subject 1> and <Subject 2> follow <Picture 2> and <Picture 3>, inside <Subject 3>. Three shots with fixed positions: the keeper at the window, the girl climbing in, a two-shot as the lamp starts to turn.
retention_analysis:
<Picture 1> ([Shot 1] first frame): fully_preserved - the lamp room, the lamp at screen-right, the window at screen-left and the keeper's pose are the exact opening frame.
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - weathered face, white beard and cream jumper remain unchanged.
<Subject 2> (appears in [Shot 2], [Shot 3]): fully_preserved - freckled face, auburn braids and yellow raincoat remain unchanged.
<Subject 3> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - curved white walls, brass lamp, window and floor hatch remain unchanged.
detailed_description:
The target video is in a naturalistic cinematic style with cold blue dusk light from the window, a warm amber glow from the lamp, soft film grain, and no text, subtitles, watermark or logos anywhere in the picture. The window stays at screen-left, the lamp at screen-right and the floor hatch at centre throughout.
[Shot 1] The shot begins from <Picture 1>: a medium-wide 35mm shot at eye level, the rain-streaked window sharp in the foreground at screen-left, the brass lamp soft at screen-right. <Subject 1>, the old keeper in the cream jumper, stands at the window with one hand flat on the cold glass. Rain runs down the pane in thin streams and his breath fogs a small patch of it. He turns his head toward the floor hatch at centre as a hollow knock sounds from below. The camera holds still.
[Shot 2] At 00:04.500, the shot cuts to a high-angle 50mm view down at the hatch at centre. The hatch swings up and <Subject 2> (S1), the girl in the yellow raincoat, climbs up through it, water dripping from her braids, and says quickly and brightly, <d>[English] The boat's in. Dad says light it now.</d> She stays half out of the hatch, looking up toward screen-right. The camera tilts up with her at a walking pace.
[Shot 3] At 00:09.000, the shot cuts to a medium two-shot on 35mm from beside the lamp: <Subject 1> (S2) in the foreground at screen-left, the girl's yellow shoulder soft behind him. He pulls the lamp lever down with both hands and says in his low, slow gravelly voice, <d>[English] Then light it we shall.</d> The great lamp begins to turn and its amber beam sweeps across his face and the walls. The camera pushes in on his face at a walking pace. The image holds until 00:15.000.
overall_soundscape:
Steady heavy rain on the glass and a low howling wind as the baseline, a hollow knock from below, the creak of the hatch hinges, dripping water, the clunk of the iron lever, and the rising mechanical hum of the turning lamp.
non_diegetic_music:
N/A
=== END EXAMPLE ===
Follow the example's format, but write richer shots using the craft above (lens, depth layers, named light,
one physical action, camera move with speed)."""


HYBRID = """

=== HYBRID RULES (measured on our renders; these override anything above) ===
- After [Shot 1], name exactly ONE subject tag per shot. When two people share the frame, tag only the one who
  acts or speaks; the other is "the listener's soft shoulder in the foreground", without a tag or name.
- Every shot where someone moves states the screen direction ("runs from screen-left to screen-right",
  "walks toward the camera", "rides away from the camera") and keeps the previous shot's direction unless the
  story turns.
- Continuity: when "Previous block ended" is given, [Shot 1] starts exactly there. Say what has already happened
  ("already beside Genzo, no longer running"). Never restage an arrival or repeat an action that is finished.
- Movement through a place (running, arriving, boarding, entering, leaving): use 2 or 3 longer shots, not many short
  ones; every cut re-places the people and the layout falls apart. This overrides the 2-3 s face-shot advice.
  In EVERY shot of such a block, state the layout: where the fixed things are in frame (the train on screen-left,
  the doorway at centre-left, the platform on screen-right), where each person is, which way they move, and where
  they are going ("runs from screen-right toward the open doorway at centre-left").
- Doors, entries and exits: say where each door or opening is in frame, which side of it is inside and which is
  outside, which side each person is on, and who passes through it in which direction ("the conductor stands
  inside the train, in the doorway at centre-left; Mira steps from the platform up through the doorway into the
  train"). A person only goes through a door when the script says so, and stays on the side they ended on.
- Props: when fixed prop lines are given, use them word for word every time the prop is seen.
- The model cuts 0.5-1.5 s LATE. A line must fit in its shot with 1.5 s to spare (about 15 letters per second
  in English), so keep lines short and speaking shots long enough. The last shot lasts at least 4 s."""
CPS = {"zh": 3.0, "ja": 4.0, "en": 15.0}
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese"}  # the official <d>[English] tag spells the name out
MOVES = r"\b(runs?|running|walks?|walking|rides?|riding|races?|racing|dash(es)?|dashing|sprints?|sprinting|strides?|hurries|hurrying|marches|marching|gallops?|galloping)\b"
RUSH = r"\b(runs?|running|races?|racing|dash(es)?|dashing|sprints?|sprinting|hurries|hurrying|rolls? in|rolling in|pulls? in|pulling in|gallops?|galloping)\b"
DIRS = r"screen-left|screen-right|toward(s)? the camera|away from the camera|left to right|right to left|into the distance"


def lint(text, lang="en", idea=None):
    """Hybrid-rule problems in a finished prompt (empty list = clean)."""
    import qc
    body = text.split("detailed_description:", 1)[-1].split("overall_soundscape:")[0]
    untimed = [m for m in re.findall(r"\[Shot (\d+)\]([^\[]*)", body) if m[0] != "1" and not re.search(r"At \d+:\d+", m[1])]
    if untimed:  # qc.parse needs every later shot's start time
        return [f"[Shot {n}] has no start time: begin it with 'At 00:SS.mmm, the shot cuts to'" for n, _ in untimed]
    shots, probs = qc.parse(text), []
    for k, (a, b, s, ds, n) in enumerate(shots):
        body = re.sub(r"<d>.*?</d>", "", s, flags=re.S)
        if k and ds and n > 1:
            probs.append(f"[Shot {k + 1}] names {n} subjects while someone speaks: tag only the speaker")
        for lg, line in ds:
            need = len(qc.norm(line)) / CPS.get(lg, 4.0)
            if need > (b - a) - 1.5:
                probs.append(f"[Shot {k + 1}] line needs {need:.1f} s of a {b - a:.1f} s shot (keep 1.5 s spare): "
                             f"shorten it or lengthen the shot")
        if re.search(MOVES, body, re.I) and not re.search(DIRS, body, re.I):
            probs.append(f"[Shot {k + 1}] someone moves but the screen direction is not stated")
    action = idea if idea is not None else re.sub(r"<d>.*?</d>", "", text, flags=re.S)  # the script says who runs
    if len(shots) > 3 and re.search(RUSH, action, re.I):
        probs.append(f"{len(shots)} shots in a block where someone runs or arrives: merge them into 2 or 3 longer "
                     "shots, each stating where the train, doors and people are")
    if shots and shots[-1][1] - shots[-1][0] < 4:
        probs.append(f"last shot is {shots[-1][1] - shots[-1][0]:.1f} s: make it at least 4 s")
    return probs



def messages(idea, seconds, aspect="16:9", lang="en", music=False, image=None, refs=(), chars="", rules="default",
             prev=None, props=None, first_frame=False):
    text = (f"Idea: {idea}{chars}\nDuration: {seconds:g} seconds. Aspect: {aspect}. Dialogue language tag: [{LANGS.get(lang, lang)}]. "
            f"Music: {'yes, write a fitting score' if music else 'N/A'}")
    if image:
        text += "\nMode: keyframe completion. The attached image is <Picture 1>, the exact first frame of [Shot 1]: " \
                "describe the people and place you see in it and start [Shot 1] from it."
    if refs:
        text += ("\nMode: keyframe completion + reference generation. <Picture 1> is the exact first frame of [Shot 1]; "
                 if first_frame else "\nMode: reference generation. ") + "Attached references, in order: " + \
                ", ".join(f"<Picture {i + 1}>" for i in range(len(refs))) + ". Look at each and say what it shows " \
                "(a character, a sheet of several characters, a place, an object) in subject_definitions."
    if prev:
        text += f"\nPrevious block ended: {prev}"
    if props:
        text += "\nFixed prop lines (use verbatim):\n" + "\n".join(f"- {k}: {v}" for k, v in props.items())
    content = [{"type": "text", "text": text}]
    for p in ([image] if image else []) + list(refs):
        mime = mimetypes.guess_type(p)[0] or "image/jpeg"
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(open(p, 'rb').read()).decode()}"}})
    return [{"role": "system", "content": SYSTEM + (HYBRID if rules == "hybrid" else "")},
            {"role": "user", "content": content}]


def check(text, seconds):
    """Problems a human would catch: missing sections, timecodes past the end, the hold line."""
    probs = [f"missing section {s}" for s in ("subject_definitions:", "summary:", "retention_analysis:",
                                              "detailed_description:", "overall_soundscape:", "non_diegetic_music:") if s not in text]
    slow = re.findall(r"\b(slowly|gently|softly|carefully|unhurried)\b",
                      re.sub(r"<d>.*?</d>|[^.]*\bvoice\b[^.]*", "", text.split("detailed_description:")[-1], flags=re.S), re.I)
    if slow:
        probs.append(f"remove the motion-damping words {sorted(set(w.lower() for w in slow))}: use strong verbs and a concrete pace")
    if f"holds until 00:{int(seconds):02d}" not in text:
        probs.append(f"last shot should end 'The image holds until 00:{int(seconds):02d}.000'")
    return probs


def ask(msgs):
    body = {"model": MODEL, "messages": msgs, "max_tokens": 16000, "temperature": 0.7, "reasoning_effort": "low"}
    hdr = {"Content-Type": "application/json", **({"Authorization": f"Bearer {KEY}"} if KEY else {})}
    req = urllib.request.Request(URL, json.dumps(body).encode(), hdr)
    msg = json.load(urllib.request.urlopen(req, timeout=1200))["choices"][0]["message"]
    text = (msg.get("content") or "").strip()
    if not text:
        sys.exit("empty reply from the LLM (reasoning used the whole budget?)")
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("idea"); ap.add_argument("--image"); ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--seconds", type=float, default=20); ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--lang", default="en"); ap.add_argument("--music", action="store_true"); ap.add_argument("--out")
    ap.add_argument("--rules", choices=["default", "hybrid"], default="default")
    ap.add_argument("--first-frame", action="store_true", help="the first --ref is the exact first frame of [Shot 1]")
    ap.add_argument("--prev", help="hybrid: how the previous block ended (continuity)")
    ap.add_argument("--props", help="hybrid: yaml of prop id -> fixed description line")
    a = ap.parse_args()
    props = None
    if a.props:
        import yaml
        props = yaml.safe_load(open(a.props)) or None
    msgs = messages(a.idea, a.seconds, a.aspect, a.lang, a.music, a.image, a.ref, "",
                    a.rules, a.prev, props, a.first_frame)
    for attempt in range(3):
        text = ask(msgs)
        probs = check(text, a.seconds) + (lint(text, a.lang, a.idea) if a.rules == "hybrid" else [])
        if not probs or attempt == 2:
            break
        print(f"[h3prompt] retry {attempt + 1}: {len(probs)} problem(s)", file=sys.stderr)
        msgs = msgs + [{"role": "assistant", "content": text},
                       {"role": "user", "content": "Fix these problems and reply with the full corrected prompt only:\n- "
                                                   + "\n- ".join(probs)}]
    if a.out:
        open(a.out, "w").write(text + "\n")
    print(text)
    for p in probs:
        print(f"[h3prompt] warning: {p}", file=sys.stderr)


if __name__ == "__main__":
    m = messages("x", 20)
    assert m[0]["role"] == "system" and len(m[1]["content"]) == 1 and "20 seconds" in m[1]["content"][0]["text"]
    assert check(SYSTEM.split("=== EXAMPLE")[1], 15) == []  # the built-in example passes its own check
    assert check("summary:", 20)  # and a broken one does not
    assert any("motion-damping" in p for p in check("detailed_description:\nHe walks slowly. The image holds until 00:05.000", 5))
    assert not any("motion-damping" in p for p in check("detailed_description:\nHe says in a slow, low voice <d>go slowly</d>.", 5))
    main()
