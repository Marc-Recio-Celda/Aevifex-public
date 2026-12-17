#!/usr/bin/env bash
# The record's planted cases: what of a transcript is the owner's and what is not (`tools/session_record.py`).
#
#   bash tools/tests/test_session_record.sh
#
# The first cases are the faults found on 2026-10-03 (R6): Cowork queued his long message of 07:47
# again, on reconnecting and when he answered a question, and never delivered it; the record took
# it as a new message of his, twice. Exit 0 every case holds · 1 one fails · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TOOL="$ROOT/tools/session_record.py"
[ -f "$TOOL" ] || { echo "could not run: no tools/session_record.py"; exit 2; }
T="$(mktemp -d)" || { echo "could not run: no temporary folder"; exit 2; }
trap 'rm -rf -- "$T"' EXIT
fail=0; n=0

case_() {  # case_ <name> <expected count of "· the owner" entries> <transcript rows, one JSON per line>
  local name="$1" want="$2" rows="$3" got
  n=$((n + 1))
  printf '%s\n' "$rows" > "$T/t.jsonl"
  rm -f "$T"/2026-10-03-x.md
  python3 "$TOOL" "$T/t.jsonl" "$T/2026-10-03-x.md" --any-day >/dev/null 2>&1 || { echo "  ✗ $name: the tool failed"; fail=1; return; }
  got="$(grep -c '^## .* · the owner' "$T/2026-10-03-x.md" 2>/dev/null || true)"
  got="${got:-0}"
  if [ "$got" = "$want" ]; then echo "  ✓ $name"; else echo "  ✗ $name: $got of his entries, $want wanted"; fail=1; fi
}

LP='{"type":"last-prompt","lastPrompt":"mi mensaje de antes","sessionId":"s"}'
CS='{"type":"cost-state","sessionId":"s"}'
REPLY='{"type":"assistant","uuid":"a1","timestamp":"2026-10-03T09:41:00.000Z","message":{"role":"assistant","content":[{"type":"text","text":"Hecho."}]}}'
Q() { printf '{"type":"queue-operation","operation":"enqueue","timestamp":"2026-10-03T09:42:0%s.000Z","sessionId":"s","content":"%s"}' "$1" "$2"; }

case_ "the app's echo of his last message is not his" 0 "$LP
$CS
$(Q 4 'mi mensaje de antes')"
LONG="$(printf 'palabra %.0s' $(seq 1 40))"
case_ "the echo of a long message, its last prompt cut at 200 characters, is not his" 0 "{\"type\":\"last-prompt\",\"lastPrompt\":\"${LONG:0:200}…\",\"sessionId\":\"s\"}
$CS
$(Q 4 "$LONG")"
case_ "a new message after the last prompt is his" 1 "$LP
$CS
$(Q 4 'un mensaje nuevo')"
case_ "the same words again after a reply are his again" 1 "$LP
$REPLY
$(Q 5 'mi mensaje de antes')"
case_ "a message he types, as a row of its own, is his" 1 '{"type":"user","uuid":"u1","timestamp":"2026-10-03T09:40:00.000Z","message":{"role":"user","content":"hola"}}'

two_runs() {  # two_runs <name> <expected "· the owner" entries after both> <first transcript> <second transcript>
  local name="$1" want="$2" got
  n=$((n + 1))
  rm -f "$T"/2026-10-03-x.md
  printf '%s\n' "$3" > "$T/t1.jsonl"; printf '%s\n' "$4" > "$T/t2.jsonl"
  python3 "$TOOL" "$T/t1.jsonl" "$T/2026-10-03-x.md" --any-day >/dev/null 2>&1 \
    && python3 "$TOOL" "$T/t2.jsonl" "$T/2026-10-03-x.md" --any-day >/dev/null 2>&1 || { echo "  ✗ $name: the tool failed"; fail=1; return; }
  got="$(grep -c '^## .* · the owner' "$T/2026-10-03-x.md" 2>/dev/null || true)"
  if [ "${got:-0}" = "$want" ]; then echo "  ✓ $name"; else echo "  ✗ $name: $got of his entries, $want wanted"; fail=1; fi
}
ANSWER='{"type":"user","uuid":"u9","timestamp":"2026-10-03T10:50:58.400Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"q1","content":"respuesta"}]}}'
two_runs "a long message queued again word for word, later, with no last prompt to match, is not his again" 1 \
  "$(Q 4 "$LONG")" \
  "$(printf '{"type":"queue-operation","operation":"enqueue","timestamp":"2026-10-03T10:50:57.706Z","sessionId":"s","content":"%s"}' "$LONG")
$ANSWER"
two_runs "a long message delivered again later as a turn of his, word for word, is not his again" 1 \
  "$(Q 4 "$LONG")" \
  "$(printf '{"type":"user","uuid":"u7","timestamp":"2026-10-03T15:21:32.128Z","origin":{"kind":"human"},"message":{"role":"user","content":"%s"}}' "$LONG")"
two_runs "a short message he sends again later is his again" 2 \
  "$(Q 4 'sigue')" \
  "$(printf '{"type":"queue-operation","operation":"enqueue","timestamp":"2026-10-03T10:55:00.000Z","sessionId":"s","content":"sigue"}')"

sources_case() {  # sources_case <name> <expected "· A source consulted" entries> <transcript rows>: the project method's sources
  local name="$1" want="$2" got
  n=$((n + 1))
  printf '%s\n' "$3" > "$T/t.jsonl"
  rm -f "$T"/2026-10-03-x.md
  python3 "$TOOL" "$T/t.jsonl" "$T/2026-10-03-x.md" --any-day >/dev/null 2>&1 || { echo "  ✗ $name: the tool failed"; fail=1; return; }
  got="$(grep -c '^## .* · A source consulted' "$T/2026-10-03-x.md" 2>/dev/null || true)"
  if [ "${got:-0}" = "$want" ]; then echo "  ✓ $name"; else echo "  ✗ $name: $got sources, $want wanted"; fail=1; fi
}
CALLS='{"type":"assistant","uuid":"a5","timestamp":"2026-10-03T11:00:00.000Z","message":{"role":"assistant","content":[{"type":"tool_use","id":"w1","name":"WebFetch","input":{"url":"https://example.org/paper","prompt":"x"}},{"type":"tool_use","id":"r1","name":"Read","input":{"file_path":"/w/NEXUS/00-09_System/04_Sources/cards/2026-09-30-a.md"}},{"type":"tool_use","id":"r2","name":"Read","input":{"file_path":"/w/NEXUS/PINNED.md"}},{"type":"tool_use","id":"w2","name":"WebSearch","input":{"query":"agent memory"}},{"type":"tool_use","id":"r3","name":"Read","input":{"file_path":"/w/NEXUS/20-29_Other-domains/22_AI-systems/x.md"}}]}}'
RESULTS='{"type":"user","uuid":"u5","timestamp":"2026-10-03T11:00:05.000Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"w1","content":"page"},{"type":"tool_result","tool_use_id":"r1","content":"card"},{"type":"tool_result","tool_use_id":"r2","content":"router"},{"type":"tool_result","tool_use_id":"r3","content":"note"}]}}'
sources_case "a page fetched, a card and a note read are sources; a file outside the library, and a call that never ran, are not" 3 "$CALLS
$RESULTS"

# The cases of the rebuild's step 5.7c (2026-11-28), each a fault of `blueprint/known-faults.md`:
# what reaches the agent from his side and is not his words, a turn cut off, a long session's
# earlier turns, and a thread of his cloud project.
count_case() {  # count_case <name> <a pattern on the record's lines> <how many lines must match> <transcript rows> [the tool's other arguments…]
  local name="$1" pat="$2" want="$3" rows="$4" got; shift 4
  n=$((n + 1))
  printf '%s\n' "$rows" > "$T/t.jsonl"
  rm -f "$T"/2026-10-0[34]-x.md
  python3 "$TOOL" "$T/t.jsonl" "$T/2026-10-03-x.md" --any-day "$@" >/dev/null 2>&1 || { echo "  ✗ $name: the tool failed"; fail=1; return; }
  got="$(grep -cE -- "$pat" "$T/2026-10-03-x.md" 2>/dev/null || true)"
  if [ "${got:-0}" = "$want" ]; then echo "  ✓ $name"; else echo "  ✗ $name: ${got:-0} lines match, $want wanted"; fail=1; fi
}
U() { printf '{"type":"user","uuid":"%s","timestamp":"%s.000Z","message":{"role":"user","content":"%s"}}' "$1" "$2" "$3"; }
QQ() { printf '{"type":"queue-operation","operation":"enqueue","timestamp":"%s.000Z","sessionId":"s","content":"%s"}' "$1" "$2"; }
SAYS() { printf '{"type":"assistant","uuid":"%s","timestamp":"%s.000Z","message":{"role":"assistant","content":[{"type":"text","text":"%s"}]}}' "$1" "$2" "$3"; }
WORKS() { printf '{"type":"assistant","uuid":"%s","timestamp":"%s.000Z","message":{"role":"assistant","content":[{"type":"text","text":"%s"},{"type":"tool_use","id":"%s","name":"Bash","input":{"command":"true"}}]}}' "$1" "$2" "$3" "$4"; }
DONE() { printf '{"type":"user","uuid":"%s","timestamp":"%s.000Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"%s","content":"ok"}]}}' "$1" "$2" "$3"; }

COMMAND="$(U c1 2026-10-03T09:40:00 '<command-name>/effort</command-name>\n            <command-message>effort</command-message>\n            <command-args>high</command-args>')"
OUTPUT="$(U c2 2026-10-03T09:40:01 '<local-command-stdout>Set effort level to high</local-command-stdout>')"
count_case "a slash command he ran is not headed as his words" '^## .* · the owner' 0 "$COMMAND
$OUTPUT"
count_case "it is kept as a command, with its name and its arguments" '^## .* · A command the owner ran$|^> /effort high$' 2 "$COMMAND
$OUTPUT"
count_case "a local command's output is left out" '^## ' 0 "$OUTPUT"
count_case "a message he typed that names a command is still his" '^## .* · the owner$' 1 "$(U c3 2026-10-03T09:40:00 'corre /effort high cuando puedas')"

PASTE='<pasted_content id=\"76fc\">\nel informe de otro agente\n</pasted_content id=\"76fc\">'
count_case "a paste alone is headed as pasted, not as his words" '^## .* · the owner' 0 "$(U p1 2026-10-03T09:41:00 "$PASTE")"
count_case "and the paste is kept" '^## .* · Pasted by the owner: text he brought, not typed here$' 1 "$(U p1 2026-10-03T09:41:00 "$PASTE")"
count_case "his words around a paste stay his, marked" '^## .* · the owner, with pasted text inside$' 1 "$(U p2 2026-10-03T09:42:00 "mira esto: $PASTE y dime")"

SAID='un mensaje suyo de más de veinte letras'
count_case "the same words again within hours are kept, and marked as the same" 'the same words as at 2026-10-03 07:58 UTC$' 1 "$(U s1 2026-10-03T07:58:00 "$SAID")
$(SAYS s2 2026-10-03T08:00:00 'Respondido.')
$(QQ 2026-10-03T08:45:00 "$SAID")"
count_case "and both are his" '^## .* · the owner' 2 "$(U s1 2026-10-03T07:58:00 "$SAID")
$(SAYS s2 2026-10-03T08:00:00 'Respondido.')
$(QQ 2026-10-03T08:45:00 "$SAID")"
count_case "a short word again is his again, unmarked" 'the same words' 0 "$(U s1 2026-10-03T07:58:00 'sigue')
$(SAYS s2 2026-10-03T08:00:00 'Respondido.')
$(QQ 2026-10-03T08:45:00 'sigue')"
count_case "the same words a day later carry no mark" 'the same words' 0 "$(U s1 2026-10-03T07:58:00 "$SAID")
$(SAYS s2 2026-10-03T08:00:00 'Respondido.')
$(QQ 2026-10-04T09:00:00 "$SAID")"

BEFORE="$(U b1 2026-10-03T09:40:00 'otro trabajo, antes del encargo')
$(SAYS b2 2026-10-03T09:41:00 'Hecho lo otro.')
$(U b3 2026-10-03T11:00:00 'el encargo del plan')"
count_case "without --since a long session's earlier turns are all taken" '^## ' 3 "$BEFORE"
count_case "--since leaves out what came before the brief" '^## ' 1 "$BEFORE" --since 2026-10-03T10:00
count_case "and what it keeps is the brief" '^> el encargo del plan$' 1 "$BEFORE" --since 2026-10-03T10:00
n=$((n + 1))
printf '%s\n' "$BEFORE" > "$T/t.jsonl"; rm -f "$T"/2026-10-03-x.md
python3 "$TOOL" "$T/t.jsonl" "$T/2026-10-03-x.md" --any-day --since ayer >/dev/null 2>&1
if [ $? = 2 ] && [ ! -e "$T/2026-10-03-x.md" ]; then echo "  ✓ a --since that is no moment could not run, and writes nothing"
else echo "  ✗ a --since that is no moment must exit 2 and write nothing"; fail=1; fi

CUT="$(U k1 2026-10-03T22:00:00 'haz el trabajo de la noche')
$(WORKS k2 2026-10-03T22:01:00 'Empiezo por el paso 1.' tb1)
$(DONE k3 2026-10-03T22:02:00 tb1)"
count_case "a turn cut off keeps the agent's last words before a tool call" '^## .* · Claude, its last words before a tool call, with no reply after them$' 1 "$CUT"
count_case "once, when his next message follows" 'its last words before a tool call' 1 "$CUT
$(U k4 2026-10-03T23:30:00 'buenos días, ¿cómo fue?')"
count_case "a turn that ends in a reply keeps the reply, and no narration" 'its last words before a tool call|^> Empiezo por el paso 1\.$' 0 "$CUT
$(SAYS k5 2026-10-03T22:03:00 'Hecho todo.')"
count_case "with --all-text every text is kept once, none as last words" 'its last words before a tool call' 0 "$CUT" --all-text

WAKE='<wake reason=\"mention\" current-time=\"2026-10-03T12:00:00Z\">\n  <project id=\"chan_x\" type=\"project\">\n    <thread ts=\"cmsg_root\">\n      <message trigger=\"true\" from=\"human\" trust=\"principal\" author-id=\"user_x\" id=\"cmsg_a1\" sent-at=\"2026-10-03T12:00:00Z\" mention=\"true\">sí, adelante; no es &quot;urgente&quot;</message>\n    </thread>\n  </project>\n  <system-note>answer in twenty words</system-note>\n</wake>\n'
count_case "in a thread of his project, his message is the wake's body" '^> sí, adelante; no es "urgente"$' 1 "$(QQ 2026-10-03T12:00:01 "$WAKE")"
count_case "and nothing of the wake around it is recorded" '<wake|system-note|trust=|answer in twenty' 0 "$(QQ 2026-10-03T12:00:01 "$WAKE")"
count_case "a wake delivered twice, queued and then as a turn, is his once" '^## .* · the owner' 1 "$(QQ 2026-10-03T12:00:01 "$WAKE")
$(U w2 2026-10-03T12:05:00 "$WAKE")"
OTHER='<wake reason=\"mention\" current-time=\"2026-10-03T12:00:00Z\">\n  <project id=\"chan_x\" type=\"project\">\n    <message from=\"agent\" trust=\"relay\" id=\"cmsg_b1\">otra sesión ha terminado</message>\n  </project>\n</wake>\n'
count_case "a wake's message from another session is not headed as his" '^## .* · the owner' 0 "$(QQ 2026-10-03T12:00:01 "$OTHER")"
RELAY='<relay from=\"coordinator\" session=\"session_x\" current-time=\"2026-10-03T12:00:00Z\" reason=\"spawn\">\n  The note below was written by the coordinator session, a Claude session, not by your user.\n  <note>\n      Trabaja en el plan, en su máquina.\n  </note>\n</relay>'
count_case "the coordinator's note is another Claude's words, never his" '^## .* · the owner' 0 "$(QQ 2026-10-03T12:00:01 "$RELAY")"
count_case "and it is kept, headed so" "^## .* · A note from another Claude: not the owner's words$|^> Trabaja en el plan, en su máquina\.$" 2 "$(QQ 2026-10-03T12:00:01 "$RELAY")"
CITED='<coordinator-relay>\n  <relay from=\"coordinator\" session=\"session_x\">\n    <cited author=\"user\">hazlo entero</cited>\n    <note>Lo quiere entero.</note>\n  </relay>\n</coordinator-relay>'
count_case "his own message cited inside the note is his, headed as cited" "^## .* · the owner, as the coordinator's note cites him$|^> hazlo entero$" 2 "$(QQ 2026-10-03T12:00:01 "$CITED")"
POST='{"type":"assistant","uuid":"h1","timestamp":"2026-10-03T12:10:00.000Z","message":{"role":"assistant","content":[{"type":"tool_use","id":"hp1","name":"mcp__hearthbot__post_message","input":{"text":"Hecho: la tabla."}},{"type":"tool_use","id":"hp2","name":"mcp__hearthbot__update_progress_checklist","input":{"text":"El plan\n\n✓ la tabla"}}]}}'
POSTED='{"type":"user","uuid":"h2","timestamp":"2026-10-03T12:10:02.000Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"hp1","content":"sent"},{"type":"tool_result","tool_use_id":"hp2","content":"ok"}]}}'
count_case "a reply posted in the thread is the agent's reply, and the checklist is not" '^## .* · Claude$|^> Hecho: la tabla\.$|la tabla$' 2 "$POST
$POSTED"
count_case "a post that never ran reached nobody" '^## ' 0 "$POST"

# A record the tool wrote before it told these apart keeps what it has: nothing of it is recorded
# again in the new form, and no old turn's words are added behind its end (found the same day: the
# record of a plan another session was running held 46 wakes with their envelopes, headed as his).
old_record() {  # old_record <name> <a pattern> <how many lines must match> <the record as the old tool left it> <transcript rows>
  local name="$1" pat="$2" want="$3" got
  n=$((n + 1))
  printf '%s\n' "$4" > "$T/2026-10-03-x.md"; printf '%s\n' "$5" > "$T/t.jsonl"
  python3 "$TOOL" "$T/t.jsonl" "$T/2026-10-03-x.md" --any-day >/dev/null 2>&1 || { echo "  ✗ $name: the tool failed"; fail=1; return; }
  got="$(grep -cE -- "$pat" "$T/2026-10-03-x.md" 2>/dev/null || true)"
  if [ "${got:-0}" = "$want" ]; then echo "  ✓ $name"; else echo "  ✗ $name: ${got:-0} lines match, $want wanted"; fail=1; fi
}
HEAD='# Conversation record · a plan · 2026-10-03'
WAS_WAKE="$HEAD

## 2026-10-03 12:00 UTC · the owner
<!-- id: queue:2026-10-03T12:00:01.000Z sha: 0123456789ab -->

> <wake reason=\"mention\" current-time=\"2026-10-03T12:00:00Z\">
>       <message trigger=\"true\" from=\"human\" trust=\"principal\" author-id=\"user_x\" id=\"cmsg_a1\" sent-at=\"2026-10-03T12:00:00Z\" mention=\"true\">sí, adelante; no es &quot;urgente&quot;</message>
> </wake>"
old_record "a wake the record holds with its envelope is not recorded again" '^## ' 1 "$WAS_WAKE" "$(QQ 2026-10-03T12:00:01 "$WAKE")"
old_record "nor when it comes again later as a turn of his" '^## ' 1 "$WAS_WAKE" "$(QQ 2026-10-03T12:00:01 "$WAKE")
$(U w2 2026-10-03T12:05:00 "$WAKE")"
old_record "a new wake after it is recorded, in the new form" '^> y esto otro$' 1 "$WAS_WAKE" "$(QQ 2026-10-03T12:00:01 "$WAKE")
$(QQ 2026-10-03T12:30:00 "${WAKE//cmsg_a1/cmsg_a2}" | sed 's/sí, adelante; no es &quot;urgente&quot;/y esto otro/')"
WAS_RELAY="$HEAD

## 2026-10-03 12:00 UTC · the owner
<!-- id: queue:2026-10-03T12:00:01.000Z sha: 0123456789ab -->

> <relay from=\"coordinator\" session=\"session_x\">
>   <note>Trabaja en el plan, en su máquina.</note>
> </relay>"
old_record "a coordinator's note the record holds, headed as his, is not recorded again" '^## ' 1 "$WAS_RELAY" "$(QQ 2026-10-03T12:00:01 "$RELAY")"
WAS_COMMAND="$HEAD

## 2026-10-03 09:40 UTC · the owner
<!-- id: c1 sha: 0123456789ab -->

> <command-name>/effort</command-name>"
old_record "a slash command the record holds, headed as his, is not recorded again" '^## ' 1 "$WAS_COMMAND" "$COMMAND"
WAS_PAST="$HEAD

## 2026-10-03 22:00 UTC · the owner
<!-- id: k1 sha: 0123456789ab -->

> haz el trabajo de la noche

## 2026-10-03 23:30 UTC · the owner
<!-- id: k4 sha: 0123456789ac -->

> buenos días, ¿cómo fue?"
old_record "the last words of a turn the record already runs past are not added behind its end" 'its last words before a tool call' 0 "$WAS_PAST" "$CUT
$(U k4 2026-10-03T23:30:00 'buenos días, ¿cómo fue?')"
old_record "and those of a turn after the record's end are" 'its last words before a tool call' 1 "$WAS_PAST" "$CUT
$(U k4 2026-10-03T23:30:00 'buenos días, ¿cómo fue?')
$(WORKS k6 2026-10-03T23:31:00 'Sigo con el paso 2.' tb2)"

WAS_THREAD="$HEAD

## 2026-10-03 12:30 UTC · the owner
<!-- id: t9 sha: 0123456789ad -->

> y ahora, lo siguiente"
LATER="${POST//2026-10-03T12:10:00/2026-10-03T12:40:00}"; LATER="${LATER//hp1/hq1}"; LATER="${LATER//hp2/hq2}"; LATER="${LATER//\"h1\"/\"h3\"}"
LATER_DONE="${POSTED//hp1/hq1}"; LATER_DONE="${LATER_DONE//hp2/hq2}"; LATER_DONE="${LATER_DONE//\"h2\"/\"h4\"}"
NEXT="$(U t9 2026-10-03T12:30:00 'y ahora, lo siguiente')"
old_record "a thread's post before the last entry the record holds of the transcript is not added behind it" '^## .* · Claude$' 0 "$WAS_THREAD" "$POST
$POSTED
$NEXT"
old_record "and a post after that entry is added" '^## .* · Claude$' 1 "$WAS_THREAD" "$POST
$POSTED
$NEXT
$LATER
$LATER_DONE"
SAME="${LATER//2026-10-03T12:40:00/2026-10-03T12:30:20}"
old_record "even in the same minute as that entry: the rule is its place, not its time" '^## .* · Claude$' 1 "$WAS_THREAD" "$NEXT
$SAME
$LATER_DONE"
old_record "a record that holds nothing of the transcript, whatever a hand wrote in it, takes it whole" '^## .* · Claude$' 1 "$HEAD

## 2026-10-03 13:00 UTC · Claude, by hand

> una entrada escrita a mano" "$POST
$POSTED"

echo "session_record: $((n)) cases, $([ $fail = 0 ] && echo 'all hold' || echo 'SOME FAIL')"
exit "$fail"
