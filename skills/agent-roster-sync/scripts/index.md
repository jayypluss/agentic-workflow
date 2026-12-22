# agent-roster-sync scripts

* [sync_agents.py](sync_agents.py) - Two-way sync between Hermes agents and the agent definitions: forward with `--check` / `--dry-run` / `--only <handle>` / `--personal-repo <path>`, and reverse with `--push` (adds definitions for Hermes agents missing from the repos; `--update-existing` also reflects drifted ones). Routes personal-section agents to the personal companion repo and everything else to the general definitions repo.
