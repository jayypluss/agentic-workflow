# agent-roster-sync

* [agent-roster-sync skill](SKILL.md) - Two-way sync between Hermes agents and the agent definitions: create missing Hermes agents and update existing ones (forward), and reflect Hermes agents back into the definitions (`--push`, reverse). Parses the general definitions repo's `agents/general-agents-definitions.md` and an optional personal companion repo's `agents/personal-agents-definitions.md`, reports repo history and drift, creates missing profiles, and rewrites only drifted SOUL.md persona and roster metadata.
* [Assets](assets/) - Persona assets for the general agents: roster summary, custom instructions appended after Role, standards-awareness flag, and rules profile.
* [Scripts](scripts/) - Two-way roster sync script: definitions parser, git-history reporter, profile creator/updater, and reverse `--push`.
