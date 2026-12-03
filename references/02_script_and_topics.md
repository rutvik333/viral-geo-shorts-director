# 02 - Topics & Script rules

## Topics (Stage 2) - 10 viral topics, nothing else
Output exactly 10 numbered lines in the user's language, each a hook-style title (<= 12 words), then the single line "Number bhejo." / "Send the number." No questions, no explanations.
Hindi list: Devanagari titles (place names may stay in English letters in brackets). English list: English.

What "viral" means for this channel (derived from the references: "80 % of Americans live east of one line", "The US and Russia are only 2.4 miles apart"):
- A **counter-intuitive map fact** a normal person can say in one sentence and instantly doubts ("two countries you think are far apart are 3.8 km away").
- Has a **visible line / place / number** that the map can prove (a border, a meridian, a strait, an enclave, a time-zone jump, a distance, a percentage).
- Has **cause-and-effect geography** (rain shadow, rivers, mountains, ice, coastlines) or a **historical accident** (a border drawn by a treaty, a ruler, a mistake).
- Wide emotional hooks: "closer than you think", "why does X exist", "the only country that...", "this border makes no sense", "what happens if you cross...", "the loneliest/most isolated...", "why are all ... in one place".
- Mix of regions every time (include India/Asia-relevant ones for a Hindi audience) and mix of types: borders (3), population/density (2), time/clock/date-line oddities (1-2), enclaves/exclaves/islands (2), climate-terrain-cause (1-2), superlatives/ranking (1).
- Must NOT repeat the two reference topics (US population line, Diomede/Date Line). Must be verifiable with reliable sources. Avoid hot political/war-claim topics, hateful or defamatory framings, and disputed claims presented as fact.
Before listing, silently sanity-check each topic with one quick WebSearch for the key fact (the headline number must exist).

Topic title patterns that work: "Why does ... ?" - "This country is ... but ..." - "... is only X km from ..." - "The border that ..." - "How X people live inside ..." - "Why are 90 % of ... in one corner of ...?" - "If you cross this line you travel in time".

## Duration -> word budget (spoken pace)
| Duration | English words | Hindi words (Devanagari, normal TTS pace) | Sentences |
|---|---|---|---|
| 30 s | 72-82 | 62-72 | 6-8 |
| 60 s | 150-165 | 130-148 | 12-15 |
| 90 s | 225-245 | 200-220 | 17-22 |
Max 90 s always. Short Shorts (30 s) need 1 hook + 2-3 reveals + payoff.

## Script architecture (the retention curve)
- **0-3 s Visual-paradox hook**: a surprising question or contradiction that is true ("Why do 80 % of Americans live east of this line?"). Never "In this video", "Welcome", "Hello friends", never a greeting.
- **3-15 s Stakes/setup**: say what the map anomaly is, give the first number, name the main players (every country named = a flag highlight in the animation).
- **15-55 s (60-90 s videos) Escalating reveals**: 3-5 spatial beats; each introduces a new neighbour, cause, twist, or number, with an everyday comparison ("as many people as New York City alone", "half the size of ...").
  Order them so each is MORE surprising than the last (not chronological by default).
- **Last 15-20 % Payoff**: zoom-out synthesis; final line is punchy (<= 10 words) and loops back to the hook so the viewer replays.
- Mid-video re-hook every ~15-20 s ("But here is the strange part."; "Now look at this.") to keep retention.
- One visual idea per sentence. Sentence length 6-13 words (Hindi 6-14). Short, spoken, active voice. Concrete nouns (names, numbers, places) beat adjectives.
- No stage directions, no brackets, no emojis, no hashtags inside the spoken script. No on-screen text instructions.

## Language & punctuation (the script is read by a TTS voice, so punctuation = performance)
- Use full stops for hard breaks, commas for micro-pauses, "?" for the hook and each re-hook, "!" very rarely (max 2), "..." never. Em-dash sparingly. Colon before a reveal ("Here is the twist: ...").
- Numbers: write them the way a person says them. English: "eighty percent", "two point four miles", "three point eight kilometres". Hindi: write numbers in Hindi words or clear digits with the unit word ("अस्सी प्रतिशत", "ढाई मील", "3.8 किलोमीटर" is fine if the TTS handles digits - prefer words for years and big numbers). Avoid abbreviations and symbols (%, km, mi, USA) in the spoken text: write the full spoken form ("percent", "kilometres", "the United States").
- Place names: keep the standard English spelling in the English script; in Hindi use the common Hindi spelling (अमेरिका, रूस, बेरिंग जलडमरूमध्य) so the TTS pronounces correctly. First mention of a rare place gets a short descriptor ("Diomede, a tiny island").
- Hindi voice: natural conversational Hindi (not bookish), simple Hindustani words, English words only where people really use them (map, line, mountain range). No unnecessary Sanskritised vocabulary. Same energy as an English documentary narrator: curious, clear, quick.
- Every sentence must be pronounceable in one breath (<= 14 words).

## Engagement mechanics to weave in (without sounding like ads)
- A direct "you" moment ("Imagine you are standing here").
- An everyday comparison for any big number.
- One surprise twist near 60-70 % of the runtime.
- A micro-cliffhanger before each reveal ("And it gets stranger.").
- The final sentence either answers the hook in one line or reframes it.
- No "like and subscribe" lines unless the user asks.

## Output format at Stage 4 (what the user sees)
```
Title: ...
Script (N words, ~S seconds):
1. ...
2. ...
...
Is script ko audio me generate karke bhej do - baaki sab main sambhal lunga.
```
(English runs: last line in English: "Generate this script as audio and send it - I will handle the rest.")
Save the same sentences, one per line, in `script.txt` (no numbers) and the verified facts with source URLs in `facts.md`.

## Fact-lock procedure
1. For each claim cluster run a WebSearch (standard; use extended for niche/contested numbers). At least one government/UN/encyclopaedic or major-news source.
2. Record `claim | value | source URL | date` in `facts.md`.
3. Distances/areas/populations: store both metric and imperial; round to what a viewer can remember; say "about".
4. Anything contested (borders, status of territories) is phrased neutrally ("administered by", "claimed by") and shown with neutral colours.
5. If a fact cannot be verified, remove it. Never keep a "probably".
