# Phase: Research

Run mode of `/proofline:research`, and step 2 of the full `/proofline:factory` run. The run is at `clarified`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

Dispatch **proofline:researcher** with the change folder and the brief. It writes `research.md` from the
repo, Context7 and the web. If Context7 reports its quota is used up, tell the user once
(a free key at context7.com lifts it) and carry on. Then `F set researched`.
